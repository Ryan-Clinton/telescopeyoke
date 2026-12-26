"""What of Ekos's log goes on the stream."""
from broadcast import ekosfeed

SPOT = ('Ekos align: 2026-12-26T21:46:25 Solution coordinates: RA (05h 18m 33s) DEC ( 34° 23\' 03") Telescope Coordinates: '
        'RA (05h 20m 13s) DEC ( 34° 32\' 55") Target Coordinates: RA (05h 20m 12s) DEC ( 34° 32\' 55")')


def shown(*said, known=lambda name: name == "IC 405"):
    return [words for _, words in ekosfeed.lines([{"at": i, "said": s} for i, s in enumerate(said)], known)]


def test_a_catalogue_object_s_lines_go_out_as_they_are():
    assert shown("Ekos goes to IC 405", SPOT)[1] == "align: " + SPOT.split("T21:46:25 ")[1]


def test_no_coordinates_for_anything_else():
    slew = 'Ekos align: 2026-12-26T21:46:20 Slewing to target coordinates: RA (05h 20m 12s) DEC ( 34° 32\' 55").'
    for lines in ((SPOT, slew), ("Ekos goes to a candidate", SPOT, slew),
                  ("Ekos goes to IC 405", "IC 405: centred by Ekos in 71 s", SPOT, slew)):
        assert not any("05h" in words or "34°" in words for words in shown(*lines))


def test_nothing_that_gives_the_site_or_the_computer_away():
    for line in ("Site latitude 55.1", "mount at Alt 48.2 Az 95.1", "Az/Alt: 1.0 55.0", "saved /home/someone/x.fits",
                 "INDI at 192.168.1.5", "Hour angle -3.2", "the token is abc", "HA: 1.2"):
        assert shown("Ekos goes to IC 405", line) == ["goes to IC 405"], line


def test_ordinary_lines_stay():
    kept = ["there in 1 s; centring", "HFR 2.05 at 10906", "align: Target is within acceptable range.",
            "for the plate solve: filter L", "after the plate solve: filter Ha"]
    assert shown("Ekos goes to IC 405", *kept)[1:] == kept


def test_the_live_camera_does_not_cover_the_log():
    import threading

    import numpy as np
    import stream
    from broadcast import streamlook
    c = streamlook.Canvas()
    streamlook.ekos_log(c, [("21:46:31", "IC 405: centred by Ekos in 71 s")])
    feed = stream.Composer.__new__(stream.Composer)
    feed.lock, feed.ready, feed.strip, feed.crawl = threading.Lock(), [], None, None
    feed.base, feed.camera_box, feed.log_top = np.asarray(c.image), streamlook.STACK_BOX, c.log_top
    x, y, w, h = streamlook.STACK_BOX
    feed.camera = type("Camera", (), {"picture": lambda self: np.full((h, w, 3), 200, np.uint8)})()
    sent = np.frombuffer(feed.next(None), np.uint8).reshape(feed.base.shape)
    assert (sent[y + 100, x + 100] == 200).all()
    assert (sent[c.log_top:y + h, x:x + w] == feed.base[c.log_top:y + h, x:x + w]).all()
