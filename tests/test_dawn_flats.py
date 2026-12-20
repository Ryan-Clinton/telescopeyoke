"""The dawn flats, and those at another gain, before the camera warms."""
import schedule


def test_flats_at_the_photometry_gain_come_before_the_warm_up(monkeypatch, tmp_path):
    import jobs
    import stacking
    sent = []

    def launch(name, command, after=(), **_):
        sent.append((name, command, list(after)))
        return name
    monkeypatch.setattr(jobs, "launch", launch)
    monkeypatch.setattr(jobs, "look", lambda _: {})
    monkeypatch.setattr(stacking, "dark_method", lambda _: "matched")
    monkeypatch.setattr(schedule.config, "hardware", lambda: {"train": {"filterwheel": True}})
    monkeypatch.setattr(schedule.config, "camera_name", lambda: "183M")
    monkeypatch.setattr(schedule, "FLATS_PID", tmp_path / "pid")
    monkeypatch.setattr(schedule, "FLATS_LOG", tmp_path / "log")
    monkeypatch.setattr(schedule, "dawn_filters", lambda: ["B", "G", "R", "L", "Ha"])
    monkeypatch.setattr(schedule, "keeper_stop", lambda: ["keeper"])
    monkeypatch.setattr(schedule, "keep_sky_scores", lambda: None)
    monkeypatch.setattr(schedule, "make_pictures", lambda after: None)
    monkeypatch.setattr(schedule, "flats_at_other_gains", lambda: {400: ["L"]})
    schedule.dawn_flats()
    assert [n for n, _, _ in sent] == ["dawn-flats", "dawn-flats-gain400", "keeper-stop"]
    assert sent[1][1][-4:] == ["--filters", "L", "--gain", "400"] and "--twilight" in sent[1][1]
    assert sent[1][2] == ["dawn-flats:ended"] and sent[2][2] == ["dawn-flats-gain400:ended"]
