"""Full size for the windows of a program we open, read from beside the telescope.

Ekos and its Bolt Guide open small whatever was done to them last time. Each
window whose title begins with one of the words asked for is filled to the
screen as it appears, once each time it is opened, so a person can still make
it smaller. X only (KStars runs there on Wayland too, through Xwayland);
anywhere else it does nothing."""
import ctypes as C
import os
import threading
import time

TITLE_BAR = 40      # pixels, outside the size a window is given


class _Message(C.Structure):
    _fields_ = [("type", C.c_int), ("serial", C.c_ulong), ("send_event", C.c_int), ("display", C.c_void_p),
                ("window", C.c_ulong), ("message_type", C.c_ulong), ("format", C.c_int), ("data", C.c_long * 5),
                ("pad", C.c_long * 12)]


class Screen:
    """The one X display, by libX11: its open windows, their titles, and the asking."""

    def __init__(self, display=None):
        self.x = C.CDLL("libX11.so.6")
        self.x.XOpenDisplay.restype = C.c_void_p
        self.x.XDefaultRootWindow.restype = self.x.XInternAtom.restype = C.c_ulong
        self.d = C.c_void_p(self.x.XOpenDisplay(display.encode() if display else None))
        if not self.d:
            raise OSError("no X display")
        # A window closed between being listed and being asked is an X error, which would end this program.
        self._ignore = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)(lambda *_: 0)
        self.x.XSetErrorHandler(self._ignore)
        self.root = self.x.XDefaultRootWindow(self.d)

    def atom(self, name):
        return self.x.XInternAtom(self.d, name.encode(), 0)

    def _property(self, window, name):
        kind, form, n, left, got = C.c_ulong(), C.c_int(), C.c_ulong(), C.c_ulong(), C.POINTER(C.c_ubyte)()
        self.x.XGetWindowProperty(self.d, C.c_ulong(window), C.c_ulong(self.atom(name)), C.c_long(0), C.c_long(4096), 0,
                                  C.c_ulong(0), C.byref(kind), C.byref(form), C.byref(n), C.byref(left), C.byref(got))
        if not got:
            return b""
        out = C.string_at(got, n.value * {8: 1, 16: 2, 32: C.sizeof(C.c_long)}.get(form.value, 0))
        self.x.XFree(got)
        return out

    def windows(self):
        """{window: title} of what is open now."""
        ids = memoryview(self._property(self.root, "_NET_CLIENT_LIST")).cast("L").tolist()
        return {w: (self._property(w, "_NET_WM_NAME") or self._property(w, "WM_NAME")).decode(errors="replace") for w in ids}

    def _ask(self, window, name, *data):
        message = _Message(type=33, window=window, message_type=self.atom(name), format=32)
        message.data[:len(data)] = data
        self.x.XSendEvent(self.d, C.c_ulong(self.root), 0, C.c_long(0x180000), C.byref(message))

    def fill(self, window):
        self._ask(window, "_NET_WM_STATE", 1, self.atom("_NET_WM_STATE_MAXIMIZED_HORZ"),
                  self.atom("_NET_WM_STATE_MAXIMIZED_VERT"), 2)
        self._ask(window, "_NET_ACTIVE_WINDOW", 2)
        # A window that belongs to another (Ekos to KStars) is not always maximised when asked: its size is asked for too.
        room = memoryview(self._property(self.root, "_NET_WORKAREA")).cast("l").tolist()[:4]
        if len(room) == 4 and not self.filled(window):
            left, top, wide, high = room
            self.x.XMoveResizeWindow(self.d, C.c_ulong(window), left, top, wide, high - TITLE_BAR)
        self.x.XFlush(self.d)

    def filled(self, window, wait=0.5):
        self.x.XSync(self.d, 0)
        time.sleep(wait)
        states = self._property(window, "_NET_WM_STATE")
        return self.atom("_NET_WM_STATE_MAXIMIZED_VERT") in memoryview(states).cast("L").tolist()


def fill_new(screen, words, done):
    """One look: windows newly open whose title begins with one of `words` filled; the ones filled, still open."""
    open_now = {w for w, title in screen.windows().items() if title.startswith(tuple(words))}
    for window in open_now - done:
        screen.fill(window)
    return open_now


def keep(words, every=1.0, display=None):
    """Fill such windows as they open, until the event it returns is set. None where there is no X."""
    if not (display or os.environ.get("DISPLAY")):
        return None
    try:
        screen = Screen(display)
    except OSError:
        return None
    stop = threading.Event()

    def watch():
        done = set()
        while not stop.wait(every):
            done = fill_new(screen, words, done)
    threading.Thread(target=watch, daemon=True).start()
    return stop
