"""The Welcome screen's way to link, permit and arm a chat (console.py save_chat): this computer's window only, and never the key."""
import types

import pytest

import chatlink
import console
import nightorder


def window(mode="app", demo=False):
    jobs = console.Jobs(demo=demo, mode=mode)
    return types.SimpleNamespace(jobs=jobs)


@pytest.fixture
def linked(monkeypatch):
    did = []
    monkeypatch.setattr(chatlink, "settings", lambda: {"url": "https://relay", "key": "SECRET"})
    monkeypatch.setattr(chatlink, "told", lambda kept, what, body=None: {"name": "Mine", "url": "https://relay/mcp", "links": [{"id": "ab", "client": "ChatGPT", "used": 0, "host": "h"}]})
    monkeypatch.setattr(chatlink, "systemctl", lambda *_: types.SimpleNamespace(stdout="active", returncode=0))
    monkeypatch.setattr(chatlink, "permit", lambda link, on: did.append((link, on)))
    monkeypatch.setattr(nightorder, "state", lambda now=None: {"armed": False, "why_not": "not armed"})
    monkeypatch.setattr(nightorder, "arm", lambda **k: did.append(("arm", k)))
    return did


def test_a_person_permits_and_arms_from_the_window_and_the_key_is_never_told(linked):
    got = console.Handler.save_chat(window(), {"do": "permit", "chat": "ab"})
    console.Handler.save_chat(window(), {"do": "trial"})
    console.Handler.save_chat(window(), {"do": "camera"})
    assert linked == [("ab", True), ("arm", {"trial": True}), ("arm", {"indoors": True})] and "SECRET" not in repr(got) and got["chats"][0]["client"] == "ChatGPT"


@pytest.mark.parametrize("who, what", [(window("companion"), {"do": "arm"}), (window(demo=True), {"do": "arm"}), (window(), {"do": "permit", "chat": "other"}), (window(), {"do": "run"})])
def test_nothing_else_may(linked, who, what):
    with pytest.raises(console.Refused):
        console.Handler.save_chat(who, what)
    assert not linked
