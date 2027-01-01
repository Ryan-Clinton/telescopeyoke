"""Work is not put down to a person without what was tried: a backup waited a day, to 1 January 2027, for a password it did not need."""
import pytest

import jobs


@pytest.fixture
def kept(monkeypatch, tmp_path):
    monkeypatch.setattr(jobs, "owed_file", lambda: tmp_path / "owed.json")
    monkeypatch.setattr(jobs, "home", lambda: tmp_path)
    return tmp_path


def later(why, *more):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("sys.argv", ["jobs.py", "bg", "again", "--later", "--why", why, *more, "--", "./ty", "backup"])
        jobs.main()


@pytest.mark.parametrize("why", [
    "the desktop's D: is mounted without uid=1000 (Ryan's password needed for the remount)",
    "Waits ONLY for Ryan's own word clearing the cooler fault of 1 January 05:42",
    "waiting for the owner", "needs the person's hands on the lead"])
def test_what_waits_on_a_person_says_what_was_tried(kept, why, capsys):
    with pytest.raises(SystemExit):
        later(why)
    assert "--tried" in capsys.readouterr().err and not jobs.owed()
    later(why, "--tried", "the times refused, not the files; without them it still fails: the disk is read-only")
    assert "the disk is read-only" in jobs.owed()[0]["tried"]


@pytest.mark.parametrize("why", ["needs a clear sky and the Moon down", "only by day, behind the KStars builds", "Ryan asked for it on 30 December"])
def test_what_waits_on_the_sky_does_not(kept, why):
    later(why)
    assert jobs.owed()[0]["tried"] is None
