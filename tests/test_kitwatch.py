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
    kitwatch.main(["--out"])
    monkeypatch.setattr(kitwatch, "present", lambda: set())        # every lead unplugged
    assert kitwatch.status()["state"] == "out" and alert.indoors() is False
    kitwatch.main(["--in"])
    monkeypatch.setattr(kitwatch, "present", lambda: {"1a86:7523"})  # plugged in indoors (darks)
    assert kitwatch.status()["state"] == "in" and alert.indoors() is True
