"""A plain acquire goes first to where the light was last centred, not to the
readings kept with its picture (17 December 2026: 9 December's readings were
4.8° in Dec from the 13 December centring)."""
import contextlib
import json

import landmark


class Seen(Exception):
    pass


def test_acquire_starts_where_it_was_last_centred(tmp_path, monkeypatch):
    monkeypatch.setattr(landmark.config, "DATA", tmp_path)
    (tmp_path / "cache").mkdir()
    landmark.last_file("led").write_text(json.dumps({"axes": [321.1451, 33.2802]}))
    note = {"name": "led", "ra_axis_deg": 321.4847, "dec_axis_deg": 38.0642, "exposure_s": 2.0}
    monkeypatch.setattr(landmark, "saved", lambda name: note)
    monkeypatch.setattr(landmark.np, "load", lambda path: None)
    seeks = []

    class Scope:
        def tracking(self, on):
            pass

        def dec_creep(self, rate):
            pass

        @contextlib.contextmanager
        def watching(self):
            yield

        def seek(self, axis, to):
            seeks.append(round(to, 4))
            if len(seeks) == 2:
                raise Seen

    try:
        landmark.acquire("led", Scope(), {}, None)
    except Seen:
        pass
    assert seeks == [33.2802, 321.1451]
