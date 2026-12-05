"""The night's cloud scores are kept as the camera is warmed: once on the
early path (release_camera), as a job beside the keeper's warm-up."""
import jobs
import keeper
import schedule


def test_release_camera_keeps_the_scores_beside_the_warm_up(monkeypatch):
    launched = []
    monkeypatch.setattr(keeper, "running", lambda: True)
    monkeypatch.setattr(jobs, "launch", lambda name, cmd, **kw: launched.append((name, cmd[1:])) or name)
    assert schedule.release_camera()
    names = [n for n, _ in launched]
    assert names.count("keeper-stop") == 1 and names.count("sky-scores") == 1
    assert [c for n, c in launched if n == "sky-scores"][0][1:] == ["--scores", "1", "--keep"]


def test_a_failed_scores_start_never_holds_the_warm_up(monkeypatch):
    def launch(name, cmd, **kw):
        if name == "sky-scores":
            raise OSError("no")
        return name
    monkeypatch.setattr(keeper, "running", lambda: True)
    monkeypatch.setattr(jobs, "launch", launch)
    assert schedule.release_camera()
