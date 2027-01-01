"""What is set in PHD2's own settings file before it starts: several stars, and no impossible Dec rate. The figures are
the calibration kept from 18 December 2026."""
import phd2

KEPT = """[profile/1]
AutoLoadCalibration=1
[profile/1/scope/calibration]
xRate=0.000837035
yRate=0.001616435
declination=0.356852
image_scale=9.54931
ra_guide_rate=0.00207771
dec_guide_rate=0.00207771
last_issue=3
[profile/1/guider/multistar]
enabled=0
[profile/1/rotator]
enabled=0
"""


def rate(text):
    return float(next(x for x in text.splitlines() if x.startswith("yRate=")).split("=")[1])


def test_the_kept_dec_rate_is_put_right_once():
    said = []
    fixed = phd2.true_dec_rate(KEPT, say=said.append)
    assert abs(rate(fixed) - 0.000893) < 2e-6 and len(said) == 1
    assert phd2.true_dec_rate(fixed, say=said.append) == fixed and len(said) == 1
    assert [a for a, b in zip(KEPT.splitlines(), fixed.splitlines()) if a != b] == ["yRate=0.001616435"]


def test_a_sound_rate_and_what_cannot_be_judged_are_left():
    for text in (KEPT.replace("0.001616435", "0.00095"), KEPT.replace("declination=0.356852", "declination=1.2"),
                 KEPT.replace("dec_guide_rate=0.00207771", "dec_guide_rate=0.00103"), "[profile/1]\n"):
        assert phd2.true_dec_rate(text, say=None) == text


def test_a_calibration_taken_in_ras_slack_is_not_used_again():
    said = []
    sound = phd2.reuse_calibration(KEPT)
    assert "ra_guide_rate=0.00207771" in KEPT and phd2.sound_ra_rate(sound, say=said.append) == sound and not said
    wrong = phd2.sound_ra_rate(sound.replace("xRate=0.000837035", "xRate=0.0021"), say=said.append)
    assert "AutoLoadCalibration=0" in wrong and "AutoLoadCalibration=1" not in wrong and len(said) == 1
    assert phd2.sound_ra_rate("[profile/1]\n", say=None) == "[profile/1]\n"


def test_several_stars_are_turned_on_and_nothing_else():
    lines = phd2.many_stars(KEPT).splitlines()
    assert lines[lines.index("[profile/1/guider/multistar]") + 1] == "enabled=1"
    assert lines[lines.index("[profile/1/rotator]") + 1] == "enabled=0" and len(lines) == len(KEPT.splitlines())
    assert phd2.many_stars("[profile/1]\n").endswith("[profile/1/guider/multistar]\nenabled=1\n")


def test_on_windows_the_persons_only_profile_is_used_and_two_are_asked_about():
    import pytest

    import phd2
    guide = phd2.Supervisor(say=lambda *_: None)
    guide._quiet_call = lambda method: [{"id": 1, "name": "My EQ6"}]
    assert guide._only_profile() == "My EQ6"
    guide._quiet_call = lambda method: [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]
    with pytest.raises(phd2.Fault, match="A, B"):
        guide._only_profile()
