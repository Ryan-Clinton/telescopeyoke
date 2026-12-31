"""An objective with no tags knows its own steps by the objects it names (26 December 2026: four false "schedule out
of step" alerts). The words are that night's."""
import config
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


def test_the_authors_pictures_are_nobody_elses(monkeypatch, tmp_path):
    """A new owner was told that the author's nebulae were their pictures in progress (31 December 2026)."""
    from planning import pictures
    assert pictures.FILE == config.DATA / "pictures.toml" and config.DATA != config.ROOT
    monkeypatch.setattr(pictures, "FILE", tmp_path / "pictures.toml")
    assert pictures.aims() == []
    (tmp_path / "pictures.toml").write_text('[[picture]]\ntarget = "M81"\naim = "galaxies"\n[[picture]]\ntarget = "M51"\naim = "x"\nstatus = "finished"\n')
    assert [p["target"] for p in pictures.aims()] == ["M81"]


def test_two_galaxies_in_one_frame_are_in_the_outlook(monkeypatch, tmp_path):
    """An owner's M81-M82 was in the plan and not in the outlook, which knows only the catalogue (31 December 2026)."""
    import agent
    from planning import pictures
    row = {"name": "x", "kind": "galaxy", "score": 1, "now": True, "best": None, "best_alt": 70, "direction": "N", "start": None, "end": None, "tags": []}
    (tmp_path / "pictures.toml").write_text('[[picture]]\ntarget = "M81-M82"\naim = "a"\n[[picture]]\ntarget = "M81-M99"\naim = "one not up"\n[[picture]]\ntarget = "M51"\naim = "b"\n')
    monkeypatch.setattr(pictures, "FILE", tmp_path / "pictures.toml")
    rep = {"targets": [dict(row, id=i) for i in ("M81", "M82", "M51")]}
    assert [p["id"] for p in agent.in_progress(rep, tmp_path)] == ["M81-M82", "M51"]


def test_the_discovery_programmes_are_said_only_to_who_wants_them(monkeypatch):
    import agent
    import onboard
    for goal, wanted in ((None, True), ("science", True), ("pictures", False), ("automate", False)):
        monkeypatch.setattr(onboard, "kept", lambda goal=goal: {"about": {"goal": goal}} if goal else {})
        assert agent.wants_science() is wanted
