"""N.I.N.A. read through its Advanced API plugin, against a stand-in that answers in the shapes its source writes."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import nina
from interface import Refusal

SEQUENCE = [{"GlobalTriggers": []},
            {"Name": "Start_Container", "Status": "FINISHED", "Items": [{"Name": "Cool Camera", "Status": "FINISHED"}]},
            {"Name": "Targets_Container", "Status": "RUNNING", "Items": [
                {"Name": "M33_Container", "Status": "RUNNING", "Items": [
                    {"Name": "Smart Exposure", "Status": "RUNNING", "ExposureTime": 30},
                    {"Name": "Center", "Status": "FAILED"}]}]},
            {"Name": "End_Container", "Status": "CREATED", "Items": [{"Name": "Park Scope", "Status": "CREATED"}]}]
ANSWERS = {
    "/version": "2.2.15.5",
    "/version/nina?friendly=true": "3.2",
    "/equipment/camera/info": {"Connected": True, "Name": "Simulator", "IsExposing": True, "Temperature": "NaN", "Battery": -1},
    "/equipment/mount/info": {"Connected": True, "Name": "Simulator", "TrackingEnabled": True, "SiteLatitude": 51.5},
    "/equipment/focuser/info": {"Connected": False},
    "/equipment/filterwheel/info": {"Connected": True, "Name": "Wheel", "SelectedFilter": {"Name": "Ha", "Id": 4}},
    "/equipment/guider/info": {"Connected": False},
    "/sequence/json": SEQUENCE,
    "/image-history": [{"TargetName": "M33", "HFR": 2.1, "Stars": 340, "Filter": "", "Gain": -1}],
    "/event-history": [{"Event": e} for e in ("CAMERA-DOWNLOAD-TIMEOUT", "SEQUENCE-STARTING", "CAMERA-DOWNLOAD-TIMEOUT", "IMAGE-SAVE",
                                              "CAMERA-DOWNLOAD-TIMEOUT", "CAMERA-DOWNLOAD-TIMEOUT")],
}


@pytest.fixture
def plugin():
    asked, answers = [], dict(ANSWERS)

    class Stand(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            said = answers.get(self.path.removeprefix("/v2/api"))
            body = said if isinstance(said, bytes) else json.dumps(
                {"Response": said if said is not None else "", "Success": said is not None, "StatusCode": 200}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    server = HTTPServer(("127.0.0.1", 0), Stand)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_port, asked, answers
    server.shutdown()
    server.server_close()


def test_a_running_night_is_read(plugin):
    port, asked, _ = plugin
    data = nina.report(port)
    assert data["sequence"] == {"loaded": True, "running": True, "now": [{"step": "Smart Exposure", "in": ["Targets", "M33"]}],
                                "steps": 4, "finished": 1, "failed": ["Center"]}
    assert data["equipment"]["filter wheel"]["SelectedFilter"] == "Ha"
    assert data["equipment"]["camera"] == {"connected": True, "Name": "Simulator", "IsExposing": True}
    assert data["last_picture"] == {"TargetName": "M33", "HFR": 2.1, "Stars": 340}
    assert data["never_came"] == {"pictures": 3, "in_a_row": 2, "lately": 3}
    assert "NEVER GAVE: 3, 3 of the last 6" in "\n".join(nina.lines(data))
    assert "Targets > M33 > Smart Exposure" in "\n".join(nina.lines(data))
    assert set(asked) == {"/v2/api" + path for what, path in nina.READS.items() if what not in ("settings", "pictures", "profiles") and not what.endswith(" choices")}


def test_a_dither_between_two_steps_is_still_a_running_night():
    tree = [{"GlobalTriggers": []}, {"Name": "Targets_Container", "Status": "RUNNING", "Items": [
        {"Name": "M42_Container", "Status": "RUNNING", "Items": [{"Name": "Take Exposure", "Status": "CREATED"}]}]}]
    said = nina.sequence(tree)
    assert said["running"] and said["now"][0]["in"] == ["Targets", "M42"]
    tree[1]["Status"] = tree[1]["Items"][0]["Status"] = "FINISHED"
    assert not nina.sequence(tree)["running"]


def test_only_phd2s_address_is_taken_from_the_settings(plugin):
    port, _, answers = plugin
    answers["/profile/show?active=true"] = {"AstrometrySettings": {"Latitude": 51.5},
                                            "GuiderSettings": {"PHD2ServerUrl": "localhost", "PHD2ServerPort": 4401}}
    assert nina.phd2_address(port) == "localhost:4401"


def test_the_site_is_not_passed_on(plugin):
    assert "51.5" not in json.dumps(nina.report(plugin[0]))


def test_nothing_that_acts_can_be_asked():
    for path in nina.READS.values():
        if path == "/profile/show?active=true":     # only returns the settings (ProfileShow in its source); /profile/change-value is what sets one
            continue
        assert path.split("?")[0].endswith(("/list-devices", "/profile/show", "/info", "/json", "/version", "/nina", "/image-history", "/event-history")), path


def test_no_sequence_open_and_no_picture_yet(plugin):
    port, _, answers = plugin
    del answers["/sequence/json"], answers["/image-history"]
    data = nina.report(port)
    assert data["sequence"] == {"loaded": False} and data["last_picture"] is None
    assert "none open" in "\n".join(nina.lines(data))


def test_not_there_is_an_answer(plugin):
    port, _, _ = plugin
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        free = s.getsockname()[1]
    assert nina.report(free) == {"answers": False}


def test_something_else_on_the_port_is_not_taken_for_it(plugin):
    port, _, answers = plugin
    answers["/version"] = b"<html>hello</html>"
    with pytest.raises(Refusal, match="is not N.I.N.A."):
        nina.report(port)


def test_windows_quotes_do_not_hide_it():
    rows = [{"ProcessId": 5, "CommandLine": '"C:\\Program Files\\N.I.N.A. - Nighttime Imaging \'N\' Astronomy\\NINA.exe"'},
            {"ProcessId": 6, "CommandLine": '"C:\\Python\\python.exe" "C:\\ty\\rain.py" --wake'}, {"ProcessId": 7, "CommandLine": None}]
    assert nina.host.windows_words(rows) == [(5, ["C:\\Program Files\\N.I.N.A. - Nighttime Imaging 'N' Astronomy\\NINA.exe"]),
                                             (6, ["C:\\Python\\python.exe", "C:\\ty\\rain.py", "--wake"]), (7, [])]


def test_the_briefing_reads_it_only_while_it_runs_and_survives_a_fault(plugin, monkeypatch):
    monkeypatch.setattr(nina, "report", lambda read=nina.report: read(plugin[0]))
    monkeypatch.setattr(nina.host, "processes", lambda: [(1, ["/usr/bin/phd2"]), (2, [])])
    assert nina.doing() == [] and plugin[1] == []
    monkeypatch.setattr(nina.host, "processes", lambda: [(1, ["NINA.exe"])])
    assert "Smart Exposure" in "\n".join(nina.doing())

    def slow():
        raise TimeoutError("timed out")
    monkeypatch.setattr(nina, "report", slow)
    assert nina.doing() == ["N.I.N.A. is running and could not be read (timed out)"]


def test_a_plugin_others_can_reach_is_said_with_how_to_close_it(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(nina.host, "WINDOWS", True)
    for said, expected in (("open\n", True), ("closed\n", False), ("", None)):
        assert nina.open_to_others(run=lambda *_, **__: SimpleNamespace(stdout=said)) is expected
    assert nina.network_lines(False) == nina.network_lines(None) == []
    assert "-LocalPort 1999 -Action Block" in nina.network_lines(True, 1999)[-1]


def test_a_missing_plugin_comes_with_what_to_press():
    said = " ".join(nina.lines({"answers": False}))
    assert "Available > Advanced API" in said and "Requires restart" in said and "Cancel" in said and "From N.I.N.A. to Mount" in said
