"""An objective with no tags knows its own steps by the objects it names (26 December 2026: four false "schedule out
of step" alerts). The words are that night's."""
import objective

NIGHT = {"words": "One showcase nebula: replace the Flaming Star's (IC 405) gain-1500 light with gain 800, after finishing Tabby's star",
         "criteria": ["Tabby's star: 34 accepted frames of 16 s"], "tags": []}


def wrong(o, *labels):
    return [s["id"] for s in objective.out_of_step(o, [{"id": x, "label": x, "status": "queued", "command": ["x"]} for x in labels])]


def test_the_nights_own_steps_are_in_step():
    assert wrong(NIGHT, "Flaming Star IC 405 Ha", "Flaming Star IC 405 SII, through cloud", "Tabby's Star, again",
                 "Wait for stars at the Flaming Star", "IC 405 Ha, 150 min") == []


def test_what_is_not_its_work_is_still_said():
    others = ["Pacman Nebula NGC 281, unguided", "M31 patrol, L reference", "XO-2 N b transit", "NGC 957 star ssy-458"]
    assert wrong(NIGHT, *others) == others


def test_a_tag_of_two_words_matches_as_it_is_written():
    o = dict(NIGHT, words="x", criteria=[], tags=["ic 405"])
    assert wrong(o, "IC405 Ha", "IC-405 SII", "IC 4051 Ha", "Flaming Star") == ["IC 4051 Ha", "Flaming Star"]
