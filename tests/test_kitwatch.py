import types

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


def test_only_the_owners_word_moves_the_kit(tmp_path, monkeypatch):
    """Unplugging every lead changes nothing: out stays out until the owner says in."""
    import alert
    monkeypatch.setattr(kitwatch, "KIT", tmp_path / "kit.json")
    monkeypatch.setattr(kitwatch, "present", lambda: {"1a86:7523"})
    pages = []
    monkeypatch.setattr(kitwatch, "page", pages.append)
    kitwatch.main(["--out"])
    monkeypatch.setattr(kitwatch, "present", lambda: set())        # every lead unplugged
    assert kitwatch.status()["state"] == "out" and alert.indoors() is False
    kitwatch.main(["--in"])
    monkeypatch.setattr(kitwatch, "present", lambda: {"1a86:7523"})  # plugged in indoors (darks)
    assert kitwatch.status()["state"] == "in" and alert.indoors() is True
    assert pages == [True, False]           # the status page on with the kit out, off with it in


def test_the_status_page_goes_on_and_off_with_the_kit(tmp_path, monkeypatch):
    import config
    import serve
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(config, "RIG", None)
    ran, said = [], []

    def run(argv, **_):
        ran.append(argv[2:])
        return types.SimpleNamespace(returncode=0, stderr="")
    kitwatch.page(True, said.append, run, tmp_path)
    assert ran == []                        # no service installed: nothing to do
    unit = tmp_path / ".config/systemd/user" / serve.SERVICE
    unit.parent.mkdir(parents=True)
    unit.write_text("")
    kitwatch.page(True, said.append, run, tmp_path)
    kitwatch.page(False, said.append, run, tmp_path)
    assert ran == [["enable", "--now", serve.SERVICE], ["disable", "--now", serve.SERVICE]]
    kitwatch.page(True, said.append, lambda *a, **k: types.SimpleNamespace(returncode=1, stderr="no bus"), tmp_path)
    assert said[-1] == "the status page did not start: no bus"


def test_a_bagging_is_not_a_new_deployment(tmp_path, monkeypatch):
    """The tripod stands where it did: polar alignment and home measured before the bag still count."""
    import readiness
    monkeypatch.setattr(kitwatch, "KIT", tmp_path / "kit.json")
    monkeypatch.setattr(kitwatch, "present", lambda: set())
    monkeypatch.setattr(kitwatch, "page", lambda on: None)
    monkeypatch.setattr(readiness, "_since_noon", lambda now: 0.0)
    clock = [1000.0]
    monkeypatch.setattr(kitwatch.time, "time", lambda: clock[0])
    for at, word in ((1000, "--out"), (2000, "--bagged"), (3000, "--out"), (4000, "--bagged"), (5000, "--out")):
        clock[0] = float(at)
        kitwatch.main([word])
    assert kitwatch.status()["since"] == 5000 and readiness.deployed(5000) == 1000
