"""direct.py's home forgotten before EQMod takes the board (indimount serve)."""
import json

import direct


def test_forget_home_clears_home_and_keeps_the_rest(tmp_path):
    path = tmp_path / "direct_mount.json"
    path.write_text(json.dumps({"home": [8388608, 8388608], "dec_sign": 1, "board": [3, "1.07", 4576000]}))
    direct.DirectHandset.forget_home("EQMod started", state_file=path)
    kept = json.loads(path.read_text())
    assert kept["home"] is None and kept["home_forgotten"] == "EQMod started"
    assert kept["dec_sign"] == 1 and kept["board"] == [3, "1.07", 4576000]


def test_power_on_counts_do_not_bring_home_back_after_eqmod(tmp_path):
    """After EQMod, Dec 0x800000 is a quarter turn from the pole: home stays unknown."""
    path = tmp_path / "direct_mount.json"
    path.write_text(json.dumps({"home": [8388608, 8388608], "dec_sign": 1, "board": [3, "1.07", 4576000]}))
    direct.DirectHandset.forget_home("EQMod started", state_file=path)

    class Board:
        counts_per_turn = {direct.RA: 4576000, direct.DEC: 4576000}

        def version(self):
            return 3, "1.07"

        def position(self, axis):
            return direct.POWER_ON

    hand = direct.DirectHandset.__new__(direct.DirectHandset)
    hand.board, hand.state_file = Board(), path
    assert hand._load()["home"] is None
