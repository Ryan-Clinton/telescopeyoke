"""A recording put on YouTube, against a pretend YouTube."""
import pytest

import youtube


class Reply:
    def __init__(self, code=200, body=None, headers=None):
        self.status_code, self.body, self.headers, self.text = code, body or {}, headers or {}, ""

    def json(self):
        return self.body


@pytest.fixture(autouse=True)
def signed_in(monkeypatch):
    monkeypatch.setattr(youtube, "_access", lambda post=None: "token")
    monkeypatch.setattr(youtube, "CHUNK", 4)


def test_it_goes_up_private_in_pieces_and_carries_on_after_a_fault(tmp_path):
    film, got, begun, faults = tmp_path / "a.mp4", bytearray(), {}, [503]
    film.write_bytes(b"0123456789")

    def post(url, **k):
        begun.update(k["json"])
        return Reply(headers={"Location": "there"})

    def put(url, data, headers, timeout):
        if data and len(got) == 4 and faults:
            return Reply(faults.pop())
        got.extend(data)
        return Reply(200, {"id": "new"}) if len(got) == 10 else Reply(308, headers={"Range": f"bytes=0-{len(got) - 1}"})
    assert youtube.upload(film, "t", "d", say=lambda w: None, post=post, put=put, sleep=lambda s: None) == "new"
    assert bytes(got) == b"0123456789"
    assert begun["status"]["privacyStatus"] == "private"


@pytest.mark.parametrize("obeys", [True, False])
def test_privacy_is_what_youtube_says_afterwards(obeys):
    status = {"privacyStatus": "private", "embeddable": True, "uploadStatus": "processed"}

    def put(url, json, **k):
        assert json["status"] == {"embeddable": True, "privacyStatus": "public"}
        if obeys:
            status.update(json["status"])
        return Reply()
    assert youtube.set_privacy("x", "public", say=lambda w: None, put=put,
                               get=lambda *a, **k: Reply(body={"items": [{"status": status}]})) is obeys
