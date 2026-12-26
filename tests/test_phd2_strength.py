"""phd2.py strength: one figure, inside its bounds, read back."""
import phd2
import pytest


class Link:
    def __init__(self, value, keeps=True):
        self.value, self.keeps, self.sent = value, keeps, []

    def call(self, method, params):
        if method == "get_algo_param_names":
            return ["algorithmName", "Hysteresis", "Aggression"]
        if method == "set_algo_param":
            self.sent.append(params)
            self.value = params[2] if self.keeps else self.value
        return self.value

    def close(self):
        pass


@pytest.mark.parametrize("was, sent", [(0.7, 0.5), (70, 50)])
def test_it_is_set_in_phd2s_own_units(was, sent):
    link = Link(was)
    assert phd2.strength("ra", 0.5, link) == (was, sent)
    assert link.sent == [["ra", "Aggression", sent]]


def test_reading_sets_nothing_and_a_wild_figure_or_a_refusal_is_said():
    link = Link(0.7)
    assert phd2.strength("ra", None, link) == (0.7, 0.7) and not link.sent
    with pytest.raises(phd2.Refusal):
        phd2.strength("ra", 3, link)
    assert not link.sent
    with pytest.raises(phd2.Refusal):
        phd2.strength("ra", 0.5, Link(0.7, keeps=False))


@pytest.mark.parametrize("refuses", [False, True])
def test_the_rigs_exposure_is_set_and_a_refusal_does_not_stop_the_run(refuses):
    said, sent = [], []

    class Phd:
        def call(self, method, params=None):
            sent.append((method, params))
            if refuses:
                raise phd2.Fault("no")
            return 2000
    sup = phd2.Supervisor.__new__(phd2.Supervisor)
    sup.link, sup.say = Phd(), said.append
    sup._our_exposure()
    assert sent[0] == ("set_exposure", [2000])
    assert ("kept its own" if refuses else "exposure set to 2 s") in said[0]
