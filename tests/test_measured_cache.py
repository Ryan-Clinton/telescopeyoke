"""variables.measured never reads back a measurement made by other code or
from other frames, and keeps the old one beside it (2 December 2026).
No hardware; a fake stack, solve and catalogue.

Run: python3 -m pytest tests/test_measured_cache.py"""
import json

import numpy as np
import pytest

import variables


@pytest.fixture
def session(tmp_path, monkeypatch):
    s = tmp_path / "20261121-190458"
    s.mkdir()
    for i in range(20):
        (s / f"light-{i:04d}.fits").write_bytes(b"x" * 10)
    import vet
    monkeypatch.setattr(vet, "restack_frames", lambda sess: sorted(sess.glob("light-*.fits")))
    import stacking
    monkeypatch.setattr(stacking, "require_frames", lambda frames, why: None)
    monkeypatch.setattr(stacking, "masters_of", lambda frames: [{"dark": "dark-v1.fits"}])
    return s


def test_fingerprint_follows_code_and_frames(session, monkeypatch):
    frames = sorted(session.glob("light-*.fits"))
    a = variables.fingerprint(frames)
    assert a == variables.fingerprint(frames)
    assert a["frame_list"] != variables.fingerprint(frames[:-1])["frame_list"]
    (session / "light-0003.fits").write_bytes(b"x" * 11)          # the same count, a different frame
    assert a["frame_list"] != variables.fingerprint(sorted(session.glob("light-*.fits")))["frame_list"]
    import stacking
    monkeypatch.setattr(stacking, "masters_of", lambda frames: [{"dark": "dark-v2.fits"}])
    assert variables.fingerprint(frames) != dict(a, frame_list=variables.fingerprint(frames)["frame_list"])   # a new dark


def test_a_stale_measurement_is_not_read_back_and_is_kept(session):
    stale = {"version": variables.VERSION, "session": session.name, "bin": 10, "frames": 20,
             "jd": [1, 2], "provenance": {"git_commit": "4d1a5775aaaa"}}
    (session / "variables-10.json").write_text(json.dumps(stale))
    said = []

    def stack(groups):
        raise RuntimeError("measured again")         # reaching here is the point

    with pytest.raises(RuntimeError, match="measured again"):
        variables.measured(session, "Tabby", 10, said.append, stack=stack)
    assert (session / "variables-10.4d1a5775.json").exists()
    assert any("measuring again" in s for s in said)


def test_a_matching_measurement_is_read_back(session):
    frames = sorted(session.glob("light-*.fits"))
    good = {"version": variables.VERSION, "fingerprint": variables.fingerprint(frames), "jd": [1, 2]}
    (session / "variables-10.json").write_text(json.dumps(good))
    r = variables.measured(session, "Tabby", 10, lambda *a: None, stack=lambda g: np.zeros(1))
    assert r["jd"] == [1, 2]
