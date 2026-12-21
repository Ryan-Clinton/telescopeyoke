"""The star watch says it is waiting for cloud, which is what keeps the stream
on air with its card (20 December 2026: the label was on another function, and
the stream stayed off after YouTube dropped it). No telescope."""
from contextlib import nullcontext

import activity
import skywatch


def test_the_watch_is_the_cloud_phase_while_it_runs(monkeypatch, tmp_path):
    monkeypatch.setattr(activity, "FILE", tmp_path / "activity.json")
    monkeypatch.setattr(skywatch, "clear_filter", lambda: None)
    monkeypatch.setattr(skywatch, "SkyCamera", nullcontext)
    import mount
    monkeypatch.setattr(mount, "not_on_sky", lambda *a, **k: None)
    during = []
    monkeypatch.setattr(skywatch, "_watch", lambda *a: during.append(activity.phase()))
    from datetime import datetime, timedelta
    skywatch.watch(f"{datetime.now() + timedelta(hours=1):%H:%M}", 60, 2.0)
    assert during == ["cloud"] and activity.phase() is None


def test_a_watch_on_the_house_is_refused_not_read_as_cloud(monkeypatch):
    # 21 December 2026: 20 minutes of frames at 335°, 69° up, behind the house.
    import mount
    monkeypatch.setattr(mount, "not_on_sky", lambda *a, **k: "at bearing 335°, 69° up, where the view is noted as blocked")
    monkeypatch.setattr(skywatch, "_watch", lambda *a: (_ for _ in ()).throw(AssertionError("watched the house")))
    from datetime import datetime, timedelta
    assert skywatch.watch(f"{datetime.now() + timedelta(hours=1):%H:%M}", 60, 2.0) is False
