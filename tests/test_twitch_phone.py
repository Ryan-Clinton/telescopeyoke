"""A lapsed Twitch sign-in sends its link to the phone, once an evening
(5 December 2026). No network.

Run: python3 -m pytest tests/test_twitch_phone.py"""
from broadcast import twitch


def test_the_link_goes_to_the_phone_once(tmp_path, monkeypatch):
    monkeypatch.setattr(twitch, "PHONE_STAMP", tmp_path / "sent")
    monkeypatch.setattr(twitch, "client_id", lambda: "x")
    monkeypatch.setattr(twitch, "login", lambda say: say("Go to https://www.twitch.tv/activate?device-code=AB "
                                                          "and approve TelescopeYoke (the code is AB).") or False)
    sent = []
    assert twitch.sign_in_by_phone(say=lambda s: None, send=sent.append, start_thread=False)
    assert len(sent) == 1 and "device-code=AB" in sent[0]
    assert not twitch.sign_in_by_phone(say=lambda s: None, send=sent.append, start_thread=False)
