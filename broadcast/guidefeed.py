"""PHD2's guiding for the stream's graph: a listener of its own on PHD2's event
server (phd2.py), which takes several. It only listens: nothing here starts,
stops or changes the guiding, and with no PHD2 there is no graph.
"""
import threading
import time

import config

TRY_S = 30                 # PHD2 not answering is asked again this often
WINDOW_S = 600             # as streamlook.GUIDE_WINDOW_S
STALE_S = 30               # no step for this long: not guiding


class Guiding:
    def __init__(self, connect=None, address=None):
        self.connect, self.address = connect or self._phd2, address
        self.link, self.scale, self.stopped = None, None, threading.Event()

    def _phd2(self):
        """PHD2 at `address`, or the one that guides this rig, if one does."""
        import phd2
        if not self.address and config.hardware().get("guider", {}).get("backend") != "phd2":
            return None
        return phd2.Phd2(self.address or phd2.address(), timeout=2.0)

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()
        return self

    def run(self):
        while not self.stopped.is_set():
            self.look()
            self.stopped.wait(TRY_S)

    def look(self):
        """Connect when there is no connection."""
        if self.link is not None and not self.link.closed:
            return
        self.link = None
        try:
            link = self.connect()
            if link is not None:
                self.scale = float(link.call("get_pixel_scale"))
                self.link = link
        except (Exception, SystemExit):       # noqa: BLE001 - no PHD2 (a Refusal exits), or not ready: no graph
            pass

    def view(self, now=None):
        """As streamlook.guiding_now: {"state", "points", "rms", "ra", "dec"}
        in arcseconds, or None when PHD2 is not guiding."""
        now, link = now or time.time(), self.link
        if link is None or link.closed or not self.scale:
            return None
        points = []
        for e in link.steps(now - WINDOW_S, now + 5):
            ago = max(0.0, now - (e.get("Timestamp") or e["_seen"]))
            lost = e["Event"] == "StarLost"
            points.append((ago, None, None) if lost else
                          (ago, e.get("RADistanceRaw", 0) * self.scale, e.get("DECDistanceRaw", 0) * self.scale))
        if not points or min(p[0] for p in points) > STALE_S:
            return None
        state = "lost" if min(points, key=lambda p: p[0])[1] is None else "guiding"
        good = [p for p in points if p[1] is not None]
        if not good:
            return {"state": state, "points": points, "rms": None}
        ra = (sum(p[1] ** 2 for p in good) / len(good)) ** 0.5
        dec = (sum(p[2] ** 2 for p in good) / len(good)) ** 0.5
        return {"state": state, "points": points, "rms": (ra ** 2 + dec ** 2) ** 0.5, "ra": ra, "dec": dec}

    def stop(self):
        self.stopped.set()
        if self.link is not None:
            self.link.close()
