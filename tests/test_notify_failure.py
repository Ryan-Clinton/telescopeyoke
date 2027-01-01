"""A message the phone could not be sent: said, kept with sent 0 for the
agent (the session hook reads cache/sent.jsonl), never an error that stops
the caller (Gate B, 22 December 2026: the demo cannot fail a real send)."""
import json

import requests

import notify


def test_a_failed_send_is_said_kept_and_never_raised(monkeypatch, tmp_path):
    monkeypatch.setattr(notify, "settings", lambda: ("token", "chat"))
    monkeypatch.setattr(notify, "quiet", lambda: False)
    monkeypatch.setattr(notify, "SENT_LOG", tmp_path / "sent.jsonl")

    def post(*args, **kwargs):
        raise requests.ConnectionError("no network")
    said = []
    assert notify.send("Observation is over.", post=post, say=said.append, sleep=lambda s: None) == 0
    assert any("not sent" in s for s in said)
    kept = json.loads((tmp_path / "sent.jsonl").read_text().splitlines()[-1])
    assert kept["sent"] == 0 and kept["text"] == "Observation is over."


def test_with_no_phone_set_up_a_message_is_kept_on_the_computer(monkeypatch, tmp_path):
    monkeypatch.setattr(notify, "settings", lambda: (None, None))
    monkeypatch.setattr(notify, "quiet", lambda: False)
    monkeypatch.setattr(notify, "SENT_LOG", tmp_path / "sent.jsonl")
    assert notify.send("The mount may still be tracking.", post=None) == 0
    assert json.loads((tmp_path / "sent.jsonl").read_text())["text"] == "The mount may still be tracking."
