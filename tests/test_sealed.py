"""The tests cannot change the real install, nor can anything they start (conftest._seal)."""
import subprocess

import pytest

import conftest

pytestmark = pytest.mark.skipif(not conftest.SEALED, reason="run without the seal")


@pytest.mark.parametrize("name", ["config.toml", "cache/keeper.json", "web/latest.json", "a-new-file"])
def test_not_by_this_process(name):
    with pytest.raises(OSError):
        open(conftest._REAL / name, "a").close()


def test_not_by_a_process_a_test_starts():
    path = conftest._REAL / "cache" / "sealed-probe"
    subprocess.run(["sh", "-c", f"setsid sh -c 'touch {path}'"], capture_output=True)
    assert not path.exists()


def test_not_by_way_of_systemd():
    path = conftest._REAL / "cache" / "sealed-probe"
    got = subprocess.run(["systemd-run", "--user", "--wait", "-q", "touch", str(path)], capture_output=True)
    assert got.returncode and not path.exists()
