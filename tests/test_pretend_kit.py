"""The demo's other devices, each asked as the real command asks the real one."""
import time

import numpy as np

import collimation
import phd2
import pretendkit
import simulator
from planning import pretendland, pretendmoon


def test_the_wheel_turns_and_then_says_where_it_is(monkeypatch):
    monkeypatch.setattr(pretendkit, "TURN_S", 0.0)
    wheel = pretendkit.WheelDevice()
    wheel.write([5])
    assert wheel.read(2) == [5, 7]
    wheel.write([0])
    assert wheel.read(2)[0] == 5


def test_the_focuser_moves_the_pretend_focus():
    simulator.set_sky(focus=1)
    link = pretendkit.FocuserLink()
    link.step_seconds = 0
    link.write(b":M-400\n")
    assert link.read(20) == b"OK -400\n" and simulator.sky()["focus"] == 0


def test_a_star_far_out_of_focus_shows_the_collimation_it_was_given():
    frame = np.zeros((300, 300), np.float32)
    ring = simulator.doughnut(30)
    frame[150 - 32:150 + 33, 150 - 32:150 + 33] = ring / ring.max() * 1000
    found = collimation.check(frame + np.random.default_rng(1).normal(0, 3, frame.shape))
    assert found["towards"] == "down" and abs(found["offset"] - simulator.SHADOW[1]) < 0.02


def test_a_galaxy_is_not_taken_for_a_stars_ring():
    y, x = np.mgrid[:300, :300]
    arm = np.hypot((y - 150) / 1.0, (x - 150) / 2.2)
    frame = 900 * np.exp(-((arm - 45) / 9) ** 2) + np.random.default_rng(1).normal(0, 3, (300, 300))
    assert collimation.check(frame.astype(np.float32)) is None


def test_the_moon_is_where_the_aim_leaves_it_and_drifts(monkeypatch):
    disc = np.ones((3, 101, 101), np.float32)
    monkeypatch.setattr(pretendmoon, "drawn", lambda name, when: disc)
    state = dict(simulator.SKY, target="Moon", aim=[0.0, 0.0], home=[0.0, 0.0], aimed_at=time.time(), focus=0)

    def middle(**changes):
        return np.array(np.nonzero(pretendmoon.seen(dict(state, **changes), 0.01, 100, (600, 800), 1)[1] > 1500)).mean(axis=1)
    here = middle()
    assert np.allclose(here, (300, 400), atol=4)
    assert abs((middle(aim=[1.0, 0.0]) - here)[1] + 60 / pretendmoon.SCALE) < 2
    assert abs(middle(aimed_at=time.time() - 100) - here)[1] > 30


def test_the_dec_gears_take_up_their_slack_before_the_tube_follows():
    def stands(dec):
        simulator.handset_state().parent.mkdir(parents=True, exist_ok=True)
        scope = simulator.SimulatedHandset(state=simulator.handset_state())
        scope.dec_axis, scope.tracking = dec, False
        scope._keep()
        return pretendland.tube()[1]
    simulator.set_sky(dec_tube=None)
    assert stands(35.0) == 35.0
    up = stands(35.1)
    assert abs(up - (35.1 - pretendland.SLACK)) < 1e-9
    assert stands(35.1 - pretendland.SLACK / 2) == up       # turned back by less than the slack: the tube stays
    assert stands(35.0) == 35.0


def test_the_roofs_hide_the_stars_while_the_mount_follows_them():
    def hidden(ra_axis, dec):
        simulator.handset_state().parent.mkdir(parents=True, exist_ok=True)
        scope = simulator.SimulatedHandset(state=simulator.handset_state())
        scope.ra_axis, scope.dec_axis, scope.tracking = ra_axis, dec, True
        scope._keep()
        ground = pretendland.view(simulator.sky(), 1.0, (110, 130))
        return 0 if ground is None else ground[1].mean()
    assert hidden(90.0, 0.0) == 0       # due south, 38 degrees up
    assert hidden(90.0, -34.0) == 1     # due south, 4 degrees up


def test_phd2s_own_log_is_read_as_a_run(tmp_path):
    log = tmp_path / "PHD2_GuideLog_x.txt"
    log.write_text("""PHD2 version 2.6.14, Log version 2.5. Log enabled at 2026-12-31 04:36:33
Guiding Begins at 2026-12-31 04:37:09
Pixel scale = 2.00 arc-sec/px, Binning = 1
Frame,Time,mount,dx,dy,RARawDistance,DECRawDistance,RAGuideDistance,DECGuideDistance,RADuration,RADirection,DECDuration,DECDirection,XStep,YStep,StarMass,SNR,ErrorCode
INFO: SETTLING STATE CHANGE, Settling started
1,1.0,"Mount",9,9,9.000,9.000,0,0,0,,0,,,,100,20.00,0
INFO: SETTLING STATE CHANGE, Settling complete
2,2.0,"Mount",0,0,0.500,-0.250,0.5,0,150,W,80,S,,,100,20.00,0
3,3.0,"DROP",,,,,,,,,,,,,0,0.00,4,"Star lost - low HFD"
Guiding Ends at 2026-12-31 04:41:26
""")
    (rows,) = phd2.frames_of(log).values()
    assert [r["state"] for r in rows] == ["guiding", "lost"]
    assert (rows[0]["ra_err"], rows[0]["dec_err"], rows[0]["pulse_s"]) == (1.0, -0.5, [0.15, -0.08])


def test_the_security_camera_shows_the_tube_and_not_the_counts(pretend_time, monkeypatch, tmp_path):
    monkeypatch.setattr(pretendkit.config, "DATA", tmp_path)
    monkeypatch.setattr(simulator, "handset_state", lambda: tmp_path / "handset.json")
    monkeypatch.setattr(simulator, "_sky_file", lambda: tmp_path / "sky.json")

    def seen_after(lead_out):
        (tmp_path / "handset.json").unlink(missing_ok=True)
        simulator.set_sky(lead_out=lead_out, seccam_view=1, seccam_light=True, slack=[0.0, 0.0])
        scope = simulator.SimulatedHandset(state=tmp_path / "handset.json")
        scope._keep()
        before = pretendkit.security_view().read_bytes()
        scope.dec_axis -= 40
        scope._geared(0, -40)
        scope._keep()
        return before != pretendkit.security_view().read_bytes()
    assert seen_after(lead_out=False)
    assert not seen_after(lead_out=True)


def test_each_fault_shows_what_only_it_would(pretend_time, monkeypatch, tmp_path):
    monkeypatch.setattr(simulator, "handset_state", lambda: tmp_path / "handset.json")
    monkeypatch.setattr(simulator, "_sky_file", lambda: tmp_path / "sky.json")

    def turned(**fault):
        """How far the tube goes for 5° on each motor, whether the motors run, and RA again once the driver is started."""
        (tmp_path / "handset.json").unlink(missing_ok=True)
        simulator.set_sky(**dict({"lead_out": False, "fault": None, "slack": [0.0, 0.0], "home": [0.0, 0.0]}, **fault))
        scope = simulator.SimulatedHandset(state=tmp_path / "handset.json")
        went = []
        for driven in (False, True):
            if driven:
                simulator.driver_started()
                scope = simulator.SimulatedHandset(state=tmp_path / "handset.json")
            else:
                heard = simulator.motors_run()
            was = simulator.tube_axes(scope)
            scope.ra_axis, scope.dec_axis = scope.ra_axis + 5, scope.dec_axis - 5
            scope._geared(5, -5)
            scope._keep()
            now = simulator.tube_axes(scope)
            went.append((round(now[0] - was[0], 6), round(now[1] - was[1], 6)))
        return went[0][0] == 5, went[0][1] == -5, heard, went[1][0] == 5
    assert turned() == (True, True, True, True)
    assert turned(lead_out=True) == (False, False, False, False)
    assert turned(fault="clutch") == (False, True, True, False)
    assert turned(fault="driver") == (False, False, False, True)
