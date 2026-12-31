"""ekospolar.py's link to KStars, with a pretend KStars at the other end (no KStars, no kit)."""
import json
import socket
import threading
import time

import pytest

import ekospolar


class KStars:
    """What KStars 3.8.6 does on the link: signs in, then waits to be told each move is done."""

    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port))
        self.sock.sendall(b"GET /message/ekos?token=x HTTP/1.1\r\nUpgrade: websocket\r\nSec-WebSocket-Key: abc\r\n\r\n")
        self.stream = self.sock.makefile("rb")
        while self.stream.readline().strip():
            pass
        self.told = []
        threading.Thread(target=self.run, daemon=True).start()

    def say(self, kind, **payload):
        data = json.dumps({"type": kind, "payload": payload}).encode()
        mask = b"\x01\x02\x03\x04"
        assert len(data) < 126
        self.sock.sendall(bytes([129, 128 | len(data)]) + mask + bytes(b ^ mask[i & 3] for i, b in enumerate(data)))

    def run(self):
        solved = 0
        while (got := ekospolar.read_frame(self.stream)):
            told = json.loads(got[2])
            self.told.append(told["type"])
            if told["type"] in ("polar_start", "polar_slew_done"):
                solved += 1
                if solved < 3:
                    self.say("new_polar_state", message="Please rotate your mount about 30 deg in RA")
                else:
                    self.say("new_polar_state", vector={"azError": -0.5, "altError": 0.25, "error": 0.56})


@pytest.fixture
def live():
    made = ekospolar.Live(port=0)
    yield made
    made.server.shutdown()
    made.server.server_close()


def test_ekos_is_told_each_move_is_done_only_after_it(live):
    kstars = KStars(live.server.server_address[1])
    live.linked()
    moves = []
    _, error = ekospolar.measure(live, lambda n: moves.append((n, kstars.told.count("polar_slew_done"))), {},
                                 say=lambda text: None, timeout=10)
    assert moves == [(1, 0), (2, 1)]
    assert error == {"az": -30, "alt": 15, "total": pytest.approx(33.6)}


def test_silence_is_an_error_not_an_answer(live):
    KStars(live.server.server_address[1])
    live.linked()
    with pytest.raises(TimeoutError):
        live.wait(ekospolar.polar("azError"), 0.2)


def test_the_simulator_is_refused_outside_its_own_network(monkeypatch):
    monkeypatch.delenv("TY_POLAR_SEALED", raising=False)
    with pytest.raises(SystemExit):
        ekospolar.Simulated()


def test_the_last_runs_log_is_kept(tmp_path):
    for n in range(12):
        (tmp_path / f"kstars-20261201-0000{n:02}.log").write_text("old")
    (tmp_path / "kstars.log").write_text("tonight")
    ekospolar.keep_log(tmp_path)
    kept = sorted(tmp_path.glob("kstars-*.log"))
    assert len(kept) == 10 and kept[-1].read_text() == "tonight" and not (tmp_path / "kstars.log").exists()
    ekospolar.keep_log(tmp_path)        # nothing to keep: no fault


def test_what_a_wrapper_started_is_found_and_told_from_a_number_used_again():
    import subprocess
    shell = subprocess.Popen(["sh", "-c", "sleep 1 & wait"])
    time.sleep(0.3)
    found = ekospolar.below(shell.pid)
    assert len(found) == 2 and found[0][0] == shell.pid and all(ekospolar.ekos.started(pid) == began for pid, began in found)
    shell.wait()
    assert all(ekospolar.ekos.started(pid) is None for pid, _ in found)


def test_a_kstars_that_is_not_ours_is_never_asked_to_quit(monkeypatch):
    """Ours finds one open already and leaves: what is on the bus then is a person's."""
    import subprocess
    asked = []
    monkeypatch.setattr(ekospolar.ekos, "close_ekos", lambda: asked.append(1))
    for command, times in (("true", 0), ("sleep 1", 1)):
        one = ekospolar.Kstars.__new__(ekospolar.Kstars)
        one.kstars = subprocess.Popen(["sh", "-c", command])
        if not times:
            one.kstars.wait()
        one.close()
        assert len(asked) == times


def test_the_seal_has_its_own_processes(monkeypatch, tmp_path):
    """Ekos ends every indiserver it can see: on 29 December 2026, the real camera's, as it cooled."""
    import types
    asked = []
    monkeypatch.setattr(ekospolar.subprocess, "run", lambda command, **k: "--pid" in command and asked.append(command) or types.SimpleNamespace(returncode=0))
    ekospolar.sealed([], home=tmp_path)
    before_the_shell = asked[0][:asked[0].index("sh")]
    assert {"-rn", "--pid", "--fork", "--mount-proc", "--kill-child"} <= set(before_the_shell)


@pytest.mark.parametrize("argv, shown", [(["--window"], True), ([], False)])
def test_only_a_run_shown_on_the_desktop_has_the_key_to_its_screen(monkeypatch, tmp_path, argv, shown):
    """The key is in the desktop's runtime folder, which the seal hides."""
    import types
    env = {}
    monkeypatch.setattr(ekospolar.subprocess, "run", lambda command, **k: env.update(k.get("env", {})) or types.SimpleNamespace(returncode=0))
    monkeypatch.delenv("TY_SIM_WINDOW", raising=False)
    (tmp_path / "key").write_text("k")
    monkeypatch.setenv("XAUTHORITY", str(tmp_path / "key"))
    ekospolar.sealed(argv, home=tmp_path / "home")
    assert (tmp_path / "home/display-key").exists() == shown
    assert env["XAUTHORITY"] == str(tmp_path / ("home/display-key" if shown else "key"))


@pytest.mark.parametrize("shared", range(3))
def test_a_seal_that_is_none_starts_nothing(shared, tmp_path):
    """`./ty ekossim seal` tries a whole one; no seal can be made inside the tests' own."""
    import subprocess
    tried = subprocess.run(["sh", "-c", ekospolar.INSIDE, "sh", ekospolar.spaces().split()[shared], "none", "touch", str(tmp_path / "started")],
                           capture_output=True, text=True)
    assert tried.returncode == ekospolar.UNSEALED and f"NOT SEALED ({ekospolar.SPACES[shared]})" in tried.stderr
    assert not (tmp_path / "started").exists()
