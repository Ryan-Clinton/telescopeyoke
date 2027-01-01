"""A frame kept as longer than it can have lasted."""
import companion


def row(start, exposure=5.0, camera="183C"):
    return {"file": f"{start}.fits", "start": start, "end": start + exposure, "exposure": exposure, "camera": camera, "object": "M31", "filter": "none",
            "gain": 100, "scale": None, "stars": 50, "flux": 1000.0, "background": 10.0, "fwhm_px": 3.0, "roundness": 0.9}


def test_exposures_begun_before_the_last_could_have_ended_are_not_good_ones():
    """As N.I.N.A. kept them on 1 January 2027: 5 s frames 3.8 s apart. The last of them has no next one, and nothing is said of it."""
    short = [row(1000.0 + 3.8 * n) for n in range(4)]
    whole = [row(2000.0 + 6.1 * n) for n in range(4)]
    companion.report(short + whole)
    assert [r["causes"][0]["cause"] if r["causes"] else None for r in short[:3]] == ["cut short"] * 3
    assert not any(c["cause"] == "cut short" for r in [short[3], *whole] for c in r["causes"])


def test_whole_second_times_a_second_camera_and_a_copy_are_not_short_frames():
    rows = [row(1000.0), row(1004.0), row(1002.0, camera="other"), row(1004.0), row(2000.0, 300.0), row(2290.0, 300.0)]
    companion.cut_short(rows)
    assert not any(r.get("cut_to") for r in rows)
