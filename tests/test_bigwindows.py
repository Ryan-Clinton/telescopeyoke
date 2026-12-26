"""Ekos's windows are filled to the screen once each time they open."""
import bigwindows


class Screen:
    def __init__(self):
        self.open, self.filled = {}, []

    def windows(self):
        return self.open

    def fill(self, window):
        self.filled.append(window)


def test_each_window_is_filled_once_each_time_it_opens():
    screen, done = Screen(), set()

    def look(**open_now):
        nonlocal done
        screen.open = {int(k[1:]): v for k, v in open_now.items()}
        done = bigwindows.fill_new(screen, ("Ekos -", "Bolt Guide"), done)
    look(w1="KStars", w2="Ekos - TY mount Profile")
    look(w1="KStars", w2="Ekos - TY mount Profile")         # made smaller by the person since: left alone
    look(w1="KStars", w2="Ekos - TY mount Profile", w3="Bolt Guide")
    look(w1="KStars", w2="Ekos - TY mount Profile")
    look(w1="KStars", w2="Ekos - TY mount Profile", w3="Bolt Guide")
    assert screen.filled == [2, 3, 3]


def test_no_screen_is_no_fault(monkeypatch):
    monkeypatch.delenv("DISPLAY", raising=False)
    assert bigwindows.keep(("Ekos -",)) is None
