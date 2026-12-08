import kitwatch


def _usb(tmp_path, devices):
    for i, (v, p) in enumerate(devices):
        d = tmp_path / f"1-{i}"
        d.mkdir()
        (d / "idVendor").write_text(v + "\n")
        (d / "idProduct").write_text(p + "\n")
    return tmp_path


def test_present_keeps_only_telescope_makers(tmp_path):
    root = _usb(tmp_path, [("0403", "6015"), ("1a86", "7523"), ("8087", "0026"), ("04f2", "b6dd")])
    assert kitwatch.present(root) == {"0403:6015", "1a86:7523"}


def _clock():
    t = [1000.0]
    return (lambda: t[0]), (lambda s: t.__setitem__(0, t[0] + s))


def test_unplugged_kit_is_recorded_in(tmp_path):
    looks = iter([{"0403:6015", "1a86:7523"}, {"0403:6015", "1a86:7523"}, {"1a86:7523"}, set(), set()])
    now, sleep = _clock()
    rec = kitwatch.watch(look=lambda: next(looks), now=now, sleep=sleep, path=tmp_path / "kit.json", say=lambda s: None)
    assert rec["state"] == "in"
    assert kitwatch.status(tmp_path / "kit.json")["state"] == "in"


def test_one_missed_look_is_not_brought_in(tmp_path):
    looks = iter([{"0403:6015"}, set(), {"0403:6015"}] + [{"0403:6015"}] * 10)
    now, sleep = _clock()
    rec = kitwatch.watch(look=lambda: next(looks), now=now, sleep=sleep, path=tmp_path / "kit.json",
                         most_s=100, say=lambda s: None)
    assert rec["state"] == "out"


def test_nothing_plugged_in_says_unknown(tmp_path):
    now, sleep = _clock()
    rec = kitwatch.watch(look=set, now=now, sleep=sleep, path=tmp_path / "kit.json", say=lambda s: None)
    assert rec["state"] == "unknown"


def test_night_end_starts_the_watch(monkeypatch):
    import jobs
    import schedule
    started = []
    monkeypatch.setattr(jobs, "launch", lambda name, command, **kw: started.append((name, command[-1])))
    schedule.watch_kit()
    assert started and started[0][0] == "kitwatch" and started[0][1].endswith("kitwatch.py")
