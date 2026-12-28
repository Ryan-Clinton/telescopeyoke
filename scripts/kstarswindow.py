"""KStars's own windows on a display nobody sees, their buttons pressed as a person would and pictures taken of them, for
the pretend runs; not a command. It goes by the names a screen reader is given (AT-SPI), so nothing in KStars is made for it:
what is pressed is what is offered to its developers. Everything is private: the display, and the accessibility service."""
import contextlib
import os
import subprocess
import time
from pathlib import Path

SIZE = 1500, 1300


@contextlib.contextmanager
def private(home):
    """A display and an accessibility service for this run, in the environment KStars is started with."""
    # A number that no display has, in either form. Xvfb's own choice of one once took the desktop's (27 December 2026).
    number = next(n for n in range(90, 200) if not os.path.lexists(f"/tmp/.X11-unix/X{n}") and not os.path.lexists(f"/tmp/.X{n}-lock"))
    folder = Path(home) / "run"         # the desktop's own service has its socket in the usual one
    folder.mkdir(mode=0o700, exist_ok=True)
    os.environ.update(DISPLAY=f":{number}", TY_SIM_WINDOW="1")
    going = [subprocess.Popen(["Xvfb", f":{number}", "-screen", "0", "{}x{}x24".format(*SIZE), "-ac"], stderr=subprocess.DEVNULL)]
    try:
        time.sleep(1)
        going.append(subprocess.Popen(["/usr/libexec/at-spi-bus-launcher", "--launch-immediately"], stderr=subprocess.DEVNULL,
                                      env=dict(os.environ, XDG_RUNTIME_DIR=str(folder))))
        time.sleep(1)
        said = subprocess.run(["gdbus", "call", "--session", "-d", "org.a11y.Bus", "-o", "/org/a11y/bus", "-m",
                               "org.a11y.Bus.GetAddress"], capture_output=True, text=True, timeout=20).stdout
        os.environ["AT_SPI_BUS_ADDRESS"] = said.split("'")[1]
        yield
    finally:
        for one in reversed(going):
            one.terminate()
            one.wait(5)


def environment():
    """The same for the sandbox KStars runs in, which is given nothing by itself."""
    address = os.environ.get("AT_SPI_BUS_ADDRESS")
    return [f"--env=AT_SPI_BUS_ADDRESS={address}", "--env=QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1",
            f"--env=DISPLAY={os.environ['DISPLAY']}"] if address and os.environ.get("TY_SIM_WINDOW") else []


def _atspi():
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi
    return Atspi


def _below(node, deep=40):
    yield node
    if deep:
        for n in range(node.get_child_count()):
            child = node.get_child_at_index(n)
            if child is not None:
                yield from _below(child, deep - 1)


def windows():
    """What is open, as role and name: said when something is not found."""
    atspi, seen = _atspi(), []
    desktop = atspi.get_desktop(0)
    for app in (desktop.get_child_at_index(n) for n in range(desktop.get_child_count())):
        for top in (app.get_child_at_index(n) for n in range(app.get_child_count())) if app else ():
            if top:
                seen.append((top.get_role_name(), top.get_name()))
    return seen


def screen(path):
    """All of the display, for when something went wrong."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-video_size", "{}x{}".format(*SIZE), "-i",
                    os.environ["DISPLAY"], "-frames:v", "1", "-update", "1", str(path)], timeout=20)


def find(name, role=None, under=None, timeout=15):
    """The first thing of this name (and role, as "push button"); what has just closed is passed over."""
    atspi, end = _atspi(), time.monotonic() + timeout
    while True:
        try:
            for node in _below(under or atspi.get_desktop(0)):
                # A window's title has the program's name after it.
                if (node.get_name() or "").replace("&", "").removesuffix(" — KStars") == name and (role is None or node.get_role_name() == role):
                    return node
        except Exception as error:      # noqa: BLE001  a window closed while it was looked through
            last = error
        else:
            last = None
        if time.monotonic() > end:
            raise TimeoutError(f"KStars shows no {role or 'thing'} called {name!r}; its windows: {windows()}" + (f" ({last})" if last else ""))
        time.sleep(0.5)


def press(name, role=None, under=None):
    node = find(name, role, under)
    if not node.get_action_iface().do_action(0):
        raise RuntimeError(f"{name!r} could not be pressed")
    return node


def press_seen(name):
    """The button of this name on the tab in front: each of Ekos's image views has the same ones."""
    atspi = _atspi()
    for node in _below(atspi.get_desktop(0)):
        if node.get_name() == name and node.get_state_set().contains(atspi.StateType.SHOWING) and node.get_action_iface():
            node.get_action_iface().do_action(0)
            time.sleep(1)
            return node
    raise RuntimeError(f"no {name!r} on the tab in front")


def show(name):
    """The tab of this name brought to the front; Ekos's own have only a picture and a hint."""
    end = time.monotonic() + 15
    while True:
        tabs = [node for node in _below(_atspi().get_desktop(0)) if node.get_role_name() == "page tab"]
        for node in tabs:
            if name in (node.get_name(), node.get_description()):
                node.get_parent().get_selection_iface().select_child(node.get_index_in_parent())
                time.sleep(2)
                return node
        if time.monotonic() > end:
            raise TimeoutError(f"no tab {name!r}: {[(t.get_name(), t.get_description()) for t in tabs]}; windows: {windows()}")
        time.sleep(0.5)


def picture(name, path):
    """The window of this name, as it looks now."""
    atspi = _atspi()
    box = find(name, "dialog").get_component_iface().get_extents(atspi.CoordType.SCREEN)
    width, height = min(box.width, SIZE[0] - box.x) // 2 * 2, min(box.height, SIZE[1] - box.y) // 2 * 2
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-video_size", f"{width}x{height}", "-i",
                    f"{os.environ['DISPLAY']}+{box.x},{box.y}", "-frames:v", "1", "-update", "1", str(path)], check=True, timeout=20)
    return path
