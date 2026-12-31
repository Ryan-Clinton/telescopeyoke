import diagnose


def test_light_near_edge_is_a_lead():
    main = {"median": 80, "spread": 20, "brightest_above_median": 9000, "brightest_edge_px": 40}
    guide = {"median": 3, "spread": 0.4, "brightest_above_median": 50}
    assert any("from the edge" in s for s in diagnose.leads(main, guide))


def test_no_sharpness_comparison_across_cameras():
    main = {"median": 81, "spread": 28, "brightest_above_median": 3657, "brightest_edge_px": 1337,
            "sharpness": 350, "state": "fresh"}
    guide = {"median": 3, "spread": 0.4, "brightest_above_median": 0, "sharpness": 1770, "state": "fresh"}
    said = diagnose.leads(main, guide)
    assert said == [s for s in said if "sharpness" not in s]
    assert any("guide camera sees nothing" in s for s in said)


def test_trip_then_outcome_matched_by_words(tmp_path, monkeypatch):
    monkeypatch.setattr(diagnose, "TRIPS", tmp_path / "trips.jsonl")
    n = diagnose.trip("check the LED for dew", "a blank frame")["id"]
    assert diagnose.past(["dew"])[0].get("outcome") is None
    diagnose.found(n, "no dew", "LED out of frame", "no", "yes", "look at the frames")
    assert diagnose.past(["dew"])[0]["outcome"]["cause"] == "LED out of frame"
    assert diagnose.past(["focuser"]) == []


def test_cameras_that_were_not_opened_are_not_blamed():
    assert any("neither camera" in s for s in diagnose.leads({}, {}))
    assert not diagnose.leads({}, {}, fresh=False)
