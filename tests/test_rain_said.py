"""The owner says "rain" with the kit outside: the park and the warm-up start by
themselves (28 December 2026). No telescope: nothing here starts the real one."""
import emergencypark
import keeper
import kitwatch
import pytest

# The owner's own messages, and what each was.
CALLS = ["Rain", "RAIN", "its raining", "rain park it", "rain park nit", "looks like rain", "fuck its raining", "ok. rain!", "Rain!!"]
# Real rain, but more than three words: the owner's limit (28 December 2026). The agent parks for these; the hook does not.
LONGER = ["its started raining heavy", "Rain. Get the camera warm", "I can feel rain", "i cant have the word rain setting that off. rain"]
TALK = ["any rain due?", "hows cloud / rain?", "ill keep an eye out for rain hows it going?", "im keeping an eye for rain",
        "ok you are hooked up i will keep an eye for rain", "drift is next after find home is finished if the rain clears",
        "your testing is next if ther rain passes and the sky clears", "check the cloud and rain forecast",
        "why did you not immediately start the camera warming when i said it looked like rain?",
        "i dont see the rain getting here until 2am chaeck your calculations", "looks like rain from 1 -3",
        "rain,py got updated make sure watch is running the new version", "yeah i dont need a rain alert when the scope is indoors",
        "Ok let's call it a night before the rain arrives. Park it and warm the c.am", "the rain has stopped", "no rain now",
        'look up what i said when "Rain is a warning, never a stop", which contradicts this was added', "rain is a warning not a stop",
        "Nah leave it too rainy", "the word rain should trigger an emergency response"]
NOT_THEIRS = ["Another Claude session sent a message:\nRain", "<task-notification>rain</task-notification>",
              "[claude-link] From hub. Rain", '<pasted_content id="1">Rain</pasted_content> look at this',
              'why? chatgpt >> "\n<pasted_content id="8bb8">\nsky\n</pasted_content id="8bb8">\n\n<pasted_content id="8bb8">\n- Monitor rain\n- Rain\n'
              '</pasted_content id="8bb8">\n"', "that was stupid chatgpt >> It is raining. Rain"]


def test_the_word_is_a_call_and_talk_about_it_is_not():
    assert [m for m in CALLS if not emergencypark.called(m)] == []
    assert [m for m in TALK + NOT_THEIRS + LONGER if emergencypark.called(m)] == []


@pytest.fixture
def kit(monkeypatch, tmp_path):
    (tmp_path / "cache").mkdir()
    monkeypatch.setattr(emergencypark.config, "DATA", tmp_path)
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "out"})
    monkeypatch.setattr(keeper, "running", lambda: True)
    monkeypatch.setattr(emergencypark, "warm_minutes", lambda: 5)
    return []


def _say(words, started, **kw):
    return emergencypark.on_their_word(words, start=lambda *a, **k: started.append(a[0]), unreachable=lambda: None, **kw)


def test_started_once_and_the_agent_told(kit):
    told = _say("Rain", kit)
    assert len(kit) == 1 and kit[0][-1].endswith("emergencypark.py")
    assert "HAS BEEN STARTED" in told and "about 5 min" in told and "ONE line" in told
    assert "already under way" in _say("its raining", kit) and len(kit) == 1


@pytest.mark.parametrize("state", ["in", "bagged", None])
def test_nothing_when_the_kit_is_not_out(kit, monkeypatch, state):
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": state})
    assert _say("Rain", kit) is None and kit == []


def test_already_unplugged_starts_nothing(kit, monkeypatch):
    monkeypatch.setattr(keeper, "running", lambda: False)
    told = emergencypark.on_their_word("Rain", start=lambda *a, **k: kit.append(a), unreachable=lambda: "no lead")
    assert "Nothing was started" in told and kit == []


def test_a_camera_ekos_had_is_warmed_when_it_comes_back(monkeypatch):
    answers, asked = iter([False, False, True, True]), []
    monkeypatch.setattr(keeper, "running", lambda: next(answers))
    monkeypatch.setattr(keeper, "ask", lambda request, quiet=False: asked.append(request))
    assert emergencypark.warm_when_back(lambda s: None, 60, sleep=lambda s: None) and asked == [("stop", True)]
