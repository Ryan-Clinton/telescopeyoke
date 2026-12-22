"""The motion lock is found in config.ROOT, so a ROOT that is not the
checkout refuses every movement (22 December 2026), while stopping still
goes through."""
import pytest

import config
import mount


def test_the_checkout_is_recognised():
    assert config.ROOT_PROBLEM is None
    assert (config.ROOT / "ty").is_file() and (config.SRC / "config.py").is_file()


@pytest.fixture
def scope(pretend_time, monkeypatch):
    monkeypatch.setenv("TY_DEMO_BOARD", "0,90")
    return mount.Mount(demo=True)


def test_a_wrong_root_refuses_movement_and_still_stops(scope, monkeypatch):
    monkeypatch.setattr(config, "ROOT_PROBLEM", "/x is not a TelescopeYoke checkout")
    with pytest.raises(mount.Refusal) as refused:
        scope.may_move()
    assert refused.value.code_name == "MOTION_LOCKED"
    scope.stop()


# Every other route to motion asks mount.motion_locked() too (22 December
# 2026): EQMod's start and PHD2's guide pulses, which reach the mount
# through INDI without Mount.may_move.

def test_a_wrong_root_is_a_lock_everywhere(monkeypatch):
    monkeypatch.setattr(config, "ROOT_PROBLEM", "/x is not a TelescopeYoke checkout")
    assert mount.motion_locked() == "/x is not a TelescopeYoke checkout"


def test_eqmod_is_not_started_with_a_wrong_root(monkeypatch):
    import indimount
    monkeypatch.setattr(config, "ROOT_PROBLEM", "/x is not a TelescopeYoke checkout")
    with pytest.raises(mount.Refusal) as refused:
        indimount.serve(say=lambda *a: None)
    assert refused.value.code_name == "MOTION_LOCKED"


def test_phd2_stops_guiding_with_a_wrong_root(monkeypatch):
    import phd2
    monkeypatch.setattr(config, "ROOT_PROBLEM", "/x is not a TelescopeYoke checkout")
    run = phd2.Supervisor(say=lambda *a: None)
    run.active = True
    with pytest.raises(phd2.Fault):
        run._unless_locked()
    assert run.active is False


def test_the_lock_file_words_are_the_reason(tmp_path, monkeypatch):
    lock = tmp_path / "MOTION_LOCKED"
    monkeypatch.setattr(mount, "LOCK_FILE", lock)
    assert mount.motion_locked() is None
    lock.write_text("rain coming\n")
    assert mount.motion_locked() == "rain coming"


def test_the_pretend_mount_stays_where_one_command_left_it(tmp_path):
    """22 December 2026: each demo command found the pretend mount at home
    again, so a GoTo was lost to the focus check after it."""
    import simulator
    state = tmp_path / "handset.json"
    first = simulator.SimulatedHandset(slew_seconds=0.0, state=state)
    first._goto(ra=first.sidereal() + 30, dec=40)       # 2 h east
    first.write(b"e")
    second = simulator.SimulatedHandset(slew_seconds=0.0, state=state)
    assert abs(second.dec_axis - 40) < 0.01 and second.tracking
    fresh = simulator.SimulatedHandset(slew_seconds=0.0)
    assert (fresh.ra_axis, fresh.dec_axis) == (0.0, 90.0)


def test_the_pretend_sky_command_is_refused_outside_the_demo(monkeypatch, capsys):
    import config
    import simulator
    monkeypatch.setattr(config, "DEMO", False)
    assert simulator.main(["sky", "--cloud", "on"]) == 2
    assert "Only in the demo" in capsys.readouterr().out


def test_the_pretend_sky_command_changes_the_demo_sky(monkeypatch, tmp_path, capsys):
    import config
    import simulator
    monkeypatch.setattr(config, "DEMO", True)
    monkeypatch.setattr(simulator, "_sky_file", lambda: tmp_path / "sky.json")
    assert simulator.main(["sky", "--cloud", "on", "--focus", "0"]) == 0
    assert simulator.sky()["cloud"] is True and simulator.sky()["focus"] == 0


def test_the_demo_never_guides_through_the_persons_phd2(monkeypatch):
    """22 December 2026: a demo guided run used 127.0.0.1:4400, the person's
    PHD2 driving the real mount, or started one with the rig's profile."""
    import config
    import phd2
    monkeypatch.setattr(config, "DEMO", True)
    assert phd2.address() == "127.0.0.1:4401"
    started = []
    monkeypatch.setattr(phd2, "_hidden_phd2", lambda instance, settings, home: started.append(
        (instance, settings, home)) or (None, 4401))
    calls = []

    class Link:
        def call(self, method, params=None):
            calls.append((method, params))
    monkeypatch.setattr(phd2, "Phd2", lambda address: Link())
    sup = phd2.Supervisor.__new__(phd2.Supervisor)
    sup.say = lambda s: None
    assert sup._launch() is True
    assert started == [(phd2.SIM_INSTANCE, phd2.SIM_PROFILE, "phd2-sim-home")]
    assert calls == [("set_exposure", [1000])]      # as sim() sets it
    assert phd2.Supervisor(say=lambda s: None).profile == "Simulator"
    monkeypatch.setattr(config, "DEMO", False)
    assert phd2.address().endswith(":4400") or "phd2_address" in str(config.hardware().get("guider", {}))


def test_the_pretend_camera_gives_a_fits_header_as_the_real_one(monkeypatch, tmp_path):
    """22 December 2026: its dict took a guided card's (value, comment) as
    the value, and the first guided demo frame could not be saved."""
    from astropy.io import fits
    import simulator
    monkeypatch.setattr(simulator, "_sky_file", lambda: tmp_path / "sky.json")
    _, header = simulator.SimulatedCamera(wait=False).frame(0.1)
    assert isinstance(header, fits.Header)
    header["GUIDED"] = (False, "not guided to its end: no guide step during it")
    assert header["GUIDED"] is False


def test_a_camera_gone_mid_step_is_kept_as_not_cloud_for_the_runner(monkeypatch, tmp_path):
    """22 December 2026, the pretend night: the camera's lead out during the
    centring ended the step on an uncaught IndiError, no refusal kept, so the
    runner would ask the satellite and could call it cloud."""
    import json
    import pytest
    import interface
    from indi import IndiError
    note = tmp_path / "refusal.json"
    monkeypatch.setenv(interface.REFUSAL_FILE, str(note))

    def work():
        raise IndiError("the camera was unplugged")
    with pytest.raises(IndiError):
        interface.main("sh" + "oot", work)
    kept = json.loads(note.read_text())
    assert kept["code"] == "CAMERA_NOT_CONNECTED" and kept["code"] in interface.NOT_CLOUD
    note.unlink()

    def other():
        raise IndiError("the mount's driver did not answer")
    with pytest.raises(IndiError):
        interface.main("mount", other)
    assert not note.exists()


def test_a_dither_failed_by_the_lock_is_said_as_the_lock(monkeypatch):
    """22 December 2026, the pretend night: the lock's watch stopped PHD2
    and the run said 'PHD2's dither did not settle: Guiding stopped.'"""
    import random
    import pytest
    import mount
    import phd2

    class Link:
        address = "127.0.0.1:4401"

        def call(self, method, params=None, timeout=None):
            return "Stopped" if method == "get_app_state" else None

        def wait_event(self, names, since, timeout):
            return {"Status": 1, "Error": "Guiding stopped"}
    sup = phd2.Supervisor(say=lambda s: None, link=Link())
    sup.scale = 1.0
    monkeypatch.setattr(mount, "motion_locked", lambda: "Gate B rehearsal")
    monkeypatch.setattr(sup, "_stop_confirmed", lambda: True)
    with pytest.raises(phd2.Fault, match="Motion is locked.*PHD2 stopped"):
        sup.dither(5, random.Random(1))
    monkeypatch.setattr(mount, "motion_locked", lambda: None)
    sup.locked = None
    with pytest.raises(phd2.Fault, match="dither did not settle"):
        sup.dither(5, random.Random(1))


def test_stop_works_on_the_demo_mount_through_its_command(tmp_path):
    """22 December 2026: the pretend handset's own 'state' (its file) hid the
    attribute mount.py reads, and the demo's ./ty mount stop crashed."""
    import os
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).parent.parent
    env = {**os.environ, "TY_DEMO": "1", "TY_DEMO_FAST": "1", "TY_DATA": str(tmp_path)}
    done = subprocess.run([sys.executable, str(root / "scripts" / "mount.py"), "stop"], cwd=root, env=env,
                          capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, (done.stdout + done.stderr)[-1500:]
