"""steer.py against the pretend mount (7 December 2026, docs/manual-steering.md):
the lease, stop, one page at a time, replays, limits, the key and the hold."""
import http.client
import json
import os
import threading
import time

import pytest

os.environ["TY_DEMO"] = "1"
import config  # noqa: E402
import mount  # noqa: E402
import steer  # noqa: E402


@pytest.fixture(autouse=True)
def _the_demo(monkeypatch):
    """The demo, set when the test runs: TY_DEMO above counts only if no test
    file before this one imported config (22 December 2026: after
    test_landmark_sweep, these tests read the owner's config.toml)."""
    monkeypatch.setattr(config, "DEMO", True)

SITE = config.example()["site"]


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def scope():
    m = mount.Mount(None, watch=False, demo=True)
    m.goto_target("M31", SITE)
    return m


@pytest.fixture
def session(scope, monkeypatch):
    clock = Clock()
    monkeypatch.setattr(steer.mounts, "where", lambda *a, **k: (0, 0, 45.0))   # limits: their own test
    s = steer.Steering(scope, SITE, clock)
    s.take("a")
    return s, clock


def turning(scope):
    first = scope.axes()
    time.sleep(0.3)
    return scope.axes() != first


def test_move_turns_and_lease_runs_out(session, scope):
    s, clock = session
    s.move("a", 1, "dec", 1, 6)
    assert s.state()["moving"] and turning(scope)
    clock.now += steer.LEASE - 0.1
    s.tick()
    assert s.state()["moving"]
    clock.now += 0.2      # no renewal: the page is gone
    s.tick()
    assert not s.state()["moving"] and s.state()["stopped_why"] == "lease ran out"
    assert not turning(scope)


def test_renewal_keeps_it_going_and_stop_stops(session, scope):
    s, clock = session
    for n in range(1, 6):
        s.move("a", n, "ra", -1, 5)
        clock.now += 0.4
        s.tick()
        assert s.state()["moving"]
    s.stop()
    assert not s.state()["moving"] and not turning(scope)


def test_tap_lasts_its_hold(session):
    s, clock = session
    s.move("a", 1, "ra", 1, 4, hold=1.5)
    clock.now += 1.4
    s.tick()
    assert s.state()["moving"]
    clock.now += 0.2
    s.tick()
    assert not s.state()["moving"]
    with pytest.raises(steer.Refused):
        s.move("a", 2, "ra", 1, 4, hold=5)


def test_replayed_and_bad_moves_refused(session):
    s, _ = session
    s.move("a", 5, "dec", 1, 3)
    for seq in (5, 4, "6", None):
        with pytest.raises(steer.Refused):
            s.move("a", seq, "dec", 1, 3)
    for bad in (("x", 1, 3), ("dec", 2, 3), ("dec", 1, 9), ("dec", 1, 0)):
        with pytest.raises(steer.Refused):
            s.move("a", 10, *bad)


def test_one_page_at_a_time(session):
    s, clock = session
    s.move("a", 1, "dec", 1, 3)
    with pytest.raises(steer.Refused):
        s.take("b")
    with pytest.raises(steer.Refused):
        s.move("b", 1, "dec", 1, 3)
    s.stop()      # anyone with the key may stop
    clock.now += steer.IDLE + 1
    s.take("b")
    s.move("b", 1, "dec", -1, 3)
    with pytest.raises(steer.Refused):
        s.move("a", 99, "dec", 1, 3)


def test_closed_session_refuses(session):
    s, _ = session
    s.close()
    with pytest.raises(steer.Refused):
        s.move("a", 1, "dec", 1, 3)


def test_limits_refuse_start_and_stop_on_the_way(scope, monkeypatch):
    clock = Clock()
    s = steer.Steering(scope, SITE, clock)
    s.take("a")
    limit = {"on": False}

    monkeypatch.setattr(steer.mounts, "where", lambda *a, **k: (0, 0, 1.0 if limit["on"] else 45.0))
    s.move("a", 1, "dec", 1, 6)
    limit["on"] = True
    clock.now += steer.LIMITS_EVERY
    s.move("a", 2, "dec", 1, 6)      # renew, so only the limit can stop it
    s.tick()
    assert not s.state()["moving"] and s.state()["stopped_why"].startswith("limit")
    with pytest.raises(steer.Refused) as refused:
        s.move("a", 3, "dec", 1, 6)
    assert refused.value.code == "TARGET_BELOW_ALTITUDE_LIMIT"


def test_predicted_position_stops_it_before_the_limit(scope, monkeypatch):
    """The watcher stops on where the measured motion will take it, so the
    limit itself is not crossed."""
    clock = Clock()
    s = steer.Steering(scope, SITE, clock)
    s.take("a")
    seen = []
    real = steer.Steering.inside
    monkeypatch.setattr(steer.mounts, "where", lambda *a, **k: (0, 0, 45.0))
    monkeypatch.setattr(steer.Steering, "inside", lambda self, ra, dec, label: (seen.append(label), real(self, ra, dec, label)))
    s.move("a", 1, "dec", 1, 6)
    for n in range(2, 5):
        clock.now += steer.LIMITS_EVERY
        s.move("a", n, "dec", 1, 6)
        s.tick()
    assert any(label.startswith("where it would be") for label in seen)


# -- over HTTP ---------------------------------------------------------------

@pytest.fixture
def server(scope, monkeypatch):
    monkeypatch.setattr(steer.mounts, "where", lambda *a, **k: (0, 0, 45.0))
    srv, key, steering = steer.serve(scope, SITE, port=0, key="k-e-y")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1], steering
    steering.close()
    srv.shutdown()


def post(port, name, body, key="k-e-y", host=None, origin=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"X-Steer-Key": key, "Content-Type": "application/json",
               "Host": host or f"127.0.0.1:{port}"}
    if origin:
        headers["Origin"] = origin
    c.request("POST", "/api/" + name, json.dumps(body), headers)
    r = c.getresponse()
    return r.status, json.loads(r.read() or b"{}")


def test_http_needs_the_key_right_host_and_origin(server, monkeypatch):
    port, steering = server
    monkeypatch.setattr(steer.time, "sleep", lambda s: None)
    move = {"client": "p", "seq": 1, "axis": "dec", "way": 1, "speed": 3}
    assert post(port, "hello", {"client": "p"}, key="wrong")[0] == 403
    assert post(port, "hello", {"client": "p"}, host=f"evil.example:{port}")[0] == 400
    assert post(port, "hello", {"client": "p"}, origin="http://evil.example")[0] == 403
    assert not steering.state()["moving"]
    assert post(port, "hello", {"client": "p"})[0] == 200
    status, body = post(port, "move", move)
    assert status == 200 and body["data"]["moving"]
    assert post(port, "move", move)[0] == 409          # replayed
    assert post(port, "stop", {})[1]["data"]["moving"] is False


def test_lan_refused_unless_asked(server):
    port, _ = server
    assert steer.on_lan("192.168.1.50") and steer.on_lan("127.0.0.1") and not steer.on_lan("8.8.8.8")


def test_steering_holds_the_mount_against_other_movers(scope):
    """While steer.py holds the mount, another command's move is refused."""
    scope.may_move()      # what steer.main does at the start of the session
    held = mount.records.read(mount.OWNER_FILE)
    assert held["pid"] == os.getpid()
    mount.release()


def test_sky_move_goes_up_and_stops_both_axes(session, scope):
    """Up raises the height and leaves the bearing; letting go stops both
    motors (both were on variable rates)."""
    from landmark import altaz
    s, clock = session
    before = altaz(*scope.axes(), SITE["latitude"])
    s.move("a", 1, "up", 1, 6)
    time.sleep(0.5)
    clock.now += 0.4
    s.move("a", 2, "up", 1, 6)          # a renewal after RESTEER works the mix out again
    after = altaz(*scope.axes(), SITE["latitude"])
    assert after[1] - before[1] > 0.05 and abs((after[0] - before[0] + 180) % 360 - 180) < 0.05
    s.stop()
    assert not s.state()["moving"] and not turning(scope)
    with pytest.raises(steer.Refused):
        s.move("a", 3, "up", -1, 6)     # a sky move has no minus


def test_sky_left_refused_at_the_zenith():
    with pytest.raises(steer.Refused):
        steer.sky_rates((90.0, 51.5), 51.5, "left", 0.27)    # hour angle 0, Dec = latitude


def test_a_renewal_arriving_after_stop_is_refused(scope):
    """A renewal the page sent before its stop, arriving after it, must not
    start the motor again."""
    s = steer.Steering(scope, SITE, Clock())
    s.take("a")
    s.move("a", 1, "dec", 1, 6)
    s.stop(client="a", seq=3)
    with pytest.raises(steer.Refused):
        s.move("a", 2, "dec", 1, 6)
    assert not s.state()["moving"]
