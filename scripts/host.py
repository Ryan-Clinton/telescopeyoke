"""What differs between Linux and Windows, in one place.

Each function has a Linux branch, which is the code the project was built and
tested with, and a Windows branch beside it. Callers do not ask which system
they are on. A rule that holds on both systems does not belong here.

Importing this also makes printed output UTF-8 on Windows when it is piped or
redirected, so "°" survives a pipe and --json output is always UTF-8.
"""
import glob
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

WINDOWS = sys.platform == "win32"
OK, WARN, FAIL = "ok", "warn", "fail"    # the same words doctor.py uses

# Passed to every helper program started in the background, so that on Windows
# it never opens a console window of its own. Nothing is passed on Linux.
QUIET = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}


# The rain watch's and cloud mask's own Python environment, and what puts it in.
WEATHER_PY = Path(__file__).resolve().parents[1] / "cache" / "weather-venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
WEATHER_INSTALL = r".\install.ps1 -Weather" if WINDOWS else "./install.sh --weather"


def try_lock(file):
    """Hold an open file for this process, or OSError at once when another holds it. Closing it lets go, as does the process ending."""
    if WINDOWS:
        import msvcrt
        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def utf8_output():
    """Windows prints Unicode to a console but uses the locale's encoding
    (cp1252 here) for a pipe or a file until Python 3.15."""
    if not WINDOWS:
        return
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


utf8_output()


# --- the handset's serial lead ----------------------------------------------

def ended(pid):
    """Whether it has ended and only waits to be collected. A schedule killed under its step stays so until the step ends, and was
    taken for a night still being run (31 December 2026)."""
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8", errors="replace") as f:
            return f.read().rpartition(")")[2].split()[0] in "ZX"
    except (OSError, IndexError):
        return False


def alive(pid):
    """Whether a process is still running. Not os.kill(pid, 0) on Windows,
    where signal 0 is CTRL_C_EVENT: it interrupted the program asking (31
    October 2026: every Windows test run on GitHub ended in a Ctrl-C)."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if WINDOWS:
        import ctypes
        kernel = ctypes.windll.kernel32
        handle = kernel.OpenProcess(0x1000, False, pid)    # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.GetLastError() == 5               # access denied: it exists
        try:
            code = ctypes.c_ulong()
            return bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259   # STILL_ACTIVE
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return not ended(pid)
    except PermissionError:
        return True
    except OSError:
        return False


def given_again(pid, path):
    """Whether process `pid` began after the file holding its number was written, so the number is another program's now. Windows gives numbers out
    again within minutes (1 January 2027: a schedule that had ended looked as if it ran, and a night was refused). Only there, where both times are
    kept by the same clock; on Linux a process's start is counted from the boot, and a clock put right since would make a live one look new."""
    if not WINDOWS:
        return False
    import ctypes
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(0x1000, False, int(pid))
    if not handle:
        return False
    try:
        times = [ctypes.c_ulonglong() for _ in range(4)]
        began = times[0].value / 1e7 - 11644473600 if kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)) else 0
        return began > os.stat(path).st_mtime + 2
    except OSError:
        return False
    finally:
        kernel.CloseHandle(handle)


def private(path):
    """Make `path` readable and writable by this user only, before a secret
    goes in it. On Windows a mode does not do that, so the file stops
    inheriting its folder's permissions and is given to this user alone."""
    os.chmod(path, 0o600)
    if WINDOWS:
        user = os.environ.get("USERNAME")
        if user:
            subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}:F"],
                           capture_output=True, timeout=30, **QUIET)


def runnable(command, windows=WINDOWS):
    """A command as this system can start it. Windows runs no script by its first line: `.\\ty rain`, which a person types and a
    shell turns into ty.cmd, was "not a valid Win32 application" in a background job (1 January 2027)."""
    if not windows or not command:
        return command
    first = re.split(r"[\\/]", command[0])[-1].lower()
    if first in ("ty", "ty.cmd"):
        return [sys.executable, str(Path(__file__).resolve().parent.parent / "ty"), *command[1:]]
    return [sys.executable, *command] if first.endswith(".py") else command


def left_running(words, **options):
    """Started to go on after whatever started it has gone. Windows ends everything in a session's "job object" with the session, as its SSH
    server's does (1 January 2027: a picture's finishing died so), so it is started outside that where Windows allows it."""
    if not WINDOWS:
        return subprocess.Popen(words, start_new_session=True, **options)
    apart = 0x00000008 | 0x00000200         # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    try:
        return subprocess.Popen(words, creationflags=apart | 0x01000000, **options)     # CREATE_BREAKAWAY_FROM_JOB
    except PermissionError:
        return subprocess.Popen(words, creationflags=apart, **options)


def windows_words(rows):
    """[(pid, [command words])] from Windows' process table. shlex leaves the quotes on a word there, and nearly every program is
    started by its path in quotes: N.I.N.A. and PHD2 were never seen running (31 December 2026)."""
    import shlex
    found = []
    for r in rows:
        try:
            words = shlex.split(r.get("CommandLine") or "", posix=False)
            found.append((int(r["ProcessId"]), [w[1:-1] if len(w) > 1 and w[0] == w[-1] == '"' else w for w in words]))
        except (KeyError, TypeError, ValueError):
            continue
    return found


def windows_processes():
    """Windows' process table as [{"ProcessId", "CommandLine"}], asked of Windows itself: 0.03 s where PowerShell took nine on a small
    computer, and the same words wherever both gave them (2 January 2027). A process that may not be looked into has None."""
    import ctypes
    from ctypes import wintypes as w
    kernel, inner, listed = ctypes.WinDLL("kernel32"), ctypes.WinDLL("ntdll"), ctypes.WinDLL("psapi")
    kernel.OpenProcess.restype, kernel.OpenProcess.argtypes, kernel.CloseHandle.argtypes = w.HANDLE, (w.DWORD, w.BOOL, w.DWORD), (w.HANDLE,)
    inner.NtQueryInformationProcess.argtypes = w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.ULONG, ctypes.c_void_p

    class Text(ctypes.Structure):
        _fields_ = [("length", w.USHORT), ("room", w.USHORT), ("at", ctypes.c_void_p)]
    pids, size = (w.DWORD * 16384)(), w.DWORD()
    if not listed.EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(size)):
        raise OSError("Windows did not list its processes")
    rows, kept = [], ctypes.create_string_buffer(70000)         # a command line is at most 32,767 characters
    for pid in pids[:size.value // ctypes.sizeof(w.DWORD)]:
        line, handle = None, kernel.OpenProcess(0x1000, False, pid)         # PROCESS_QUERY_LIMITED_INFORMATION
        if handle:
            if inner.NtQueryInformationProcess(handle, 60, kept, len(kept), None) == 0:         # ProcessCommandLineInformation, Windows 8.1 on
                text = Text.from_buffer(kept)
                line = ctypes.wstring_at(text.at, text.length // 2) if text.at else None
            kernel.CloseHandle(handle)
        rows.append({"ProcessId": pid, "CommandLine": line})
    return rows


def processes():
    """[(pid, [command words])] of the running processes: /proc on Linux,
    Windows' own table there, through PowerShell if it will not say; [] if none answers."""
    if WINDOWS:
        try:
            rows = windows_processes()
            if any(r["CommandLine"] for r in rows):
                return windows_words(rows)
        except (OSError, AttributeError, ValueError):
            pass
        import json
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  "Get-CimInstance Win32_Process | Select-Object ProcessId,CommandLine | ConvertTo-Json"],
                                 capture_output=True, text=True, timeout=30, **QUIET).stdout
            rows = json.loads(out or "[]")
        except (OSError, subprocess.TimeoutExpired, ValueError):
            return []
        rows = [rows] if isinstance(rows, dict) else rows
        return windows_words(rows)
    found = []
    for proc in glob.glob("/proc/[0-9]*"):
        try:
            with open(f"{proc}/cmdline", "rb") as f:
                words = [w.decode(errors="replace") for w in f.read().split(b"\0") if w]
        except OSError:
            continue
        found.append((int(proc.rsplit("/", 1)[1]), words))
    return found


# What makes a process one install's rather than another's: its checkout and
# the settings that choose its data (config.py). Two installs on one machine
# (the owner's and the demo, or a test clone) run the same script names, and a
# night's end or a rain guard found by name alone could stop the other's
# (22 December 2026, the qualification review).
INSTALL_KEYS = ("TY_DATA", "TY_DEMO", "TY_RIG", "TY_HOME")


def install_of(pid, words, environ=None, cwd=None):
    """(checkout, TY_DATA, TY_DEMO, TY_RIG, TY_HOME) of a process, or None when
    it cannot be read (another user's): Linux only."""
    try:
        if environ is None:
            with open(f"/proc/{pid}/environ", "rb") as f:
                environ = dict(w.decode(errors="replace").split("=", 1)
                               for w in f.read().split(b"\0") if b"=" in w)
        cwd = cwd if cwd is not None else os.readlink(f"/proc/{pid}/cwd")
    except OSError:
        return None
    script = next((w for w in words if w.endswith(".py") or Path(w).name == "ty"), None)
    if not script:
        return None
    path = Path(cwd, script).resolve()
    root = path.parent.parent if path.parent.name == "scripts" else path.parent
    data = environ.get("TY_DATA", "")
    if data:
        data = str(Path(cwd, data).resolve())
    return (str(root),) + (data,) + tuple(environ.get(k, "") for k in INSTALL_KEYS[1:])


def this_install():
    import config
    data = os.environ.get("TY_DATA", "")
    return (str(config.ROOT.resolve()), str(Path(data).resolve()) if data else "") + tuple(
        os.environ.get(k, "") for k in INSTALL_KEYS[1:])


def ours():
    """processes() of this install only. On Windows, where another process's
    settings cannot be read, every process, as before."""
    found = processes()
    if WINDOWS:
        return found
    me = this_install()
    return [(pid, words) for pid, words in found if install_of(pid, words) == me]


def interrupt(pid):
    """Ask a process to stop as Ctrl-C would, so it closes what it holds.
    Windows cannot send another console's process a Ctrl-C: it is ended."""
    import signal
    os.kill(pid, signal.SIGTERM if WINDOWS else signal.SIGINT)


def serial_ports():
    """Every serial port seen, as (device, description) pairs."""
    if not WINDOWS:
        return [(port, Path(port).name) for port in sorted(glob.glob("/dev/serial/by-id/*"))]
    try:
        from serial.tools import list_ports
    except ImportError:     # before the installer: Plug and Play's own list of ports
        return windows_ports()
    return sorted((p.device, p.description or "") for p in list_ports.comports())


def windows_ports(listing=None):
    """The COM ports Windows has, as (device, name), from Plug and Play's
    Ports class (whose FriendlyName lines `listing` stands in for): what
    serial_ports gives before pyserial is installed. Reads only."""
    if listing is None:
        command = "Get-PnpDevice -PresentOnly -Class Ports | ForEach-Object { $_.FriendlyName }"
        try:
            listing = subprocess.run(["powershell", "-NoProfile", "-Command", command],
                                     capture_output=True, text=True, timeout=30, **QUIET).stdout
        except (OSError, subprocess.SubprocessError):
            return []
    return sorted((m.group(1), line.strip()) for line in listing.splitlines()
                  if (m := re.search(r"\((COM\d+)\)", line)))


def serial_details():
    """Every serial port with what its USB adapter says of itself: for a
    hardware report, where the adapter's make is how a controller is told
    from a handset's lead. Each is {"device", "description", "maker", "usb",
    "local"}: "local" tells two identical adapters apart on this computer, a
    hash of the adapter's serial number (or, without one, the USB socket it
    hangs from), never the number itself, and never put in a report."""
    try:
        from serial.tools import list_ports
        ports = sorted(list_ports.comports(), key=lambda p: p.device)
    except Exception:       # pyserial missing or the system will not list them: the names alone
        return [{"device": device, "description": name, "maker": "", "usb": "", "local": ""}
                for device, name in serial_ports()]
    import hashlib

    def local(p):
        own = getattr(p, "serial_number", None) or getattr(p, "location", None)
        return hashlib.sha256(str(own).encode()).hexdigest()[:12] if own else ""
    return [{"device": p.device, "description": p.description or "", "maker": p.manufacturer or "",
             "usb": f"{p.vid:04X}:{p.pid:04X}" if p.vid is not None and p.pid is not None else "", "local": local(p)}
            for p in ports if WINDOWS or p.vid is not None]      # Linux lists sixteen ttyS that are nothing


def usb_devices(listing=None):
    """Every USB device plugged in, one entry each (two of the same make and
    model are two entries), as [{"usb": "vvvv:pppp", "name"}], from what the
    system already holds: nothing is sent to any device. Linux reads /sys;
    Windows asks Plug and Play (PowerShell), whose answer `listing` stands in
    for (its InstanceId and FriendlyName lines)."""
    found = []
    if WINDOWS or listing is not None:
        if listing is None:
            command = ("Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\\VID_*' } | "
                       "ForEach-Object { $_.InstanceId + '|' + $_.FriendlyName }")
            try:
                listing = subprocess.run(["powershell", "-NoProfile", "-Command", command],
                                         capture_output=True, text=True, timeout=30, **QUIET).stdout
            except (OSError, subprocess.SubprocessError):
                return []
        for line in listing.splitlines():
            ids = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})(&MI_)?", line, re.I)
            # A device with several interfaces (&MI_) is listed again for
            # each: the device itself is the line without one.
            if ids and not ids.group(3):
                name = line.split("|", 1)[1].strip() if "|" in line else ""
                found.append({"usb": f"{ids.group(1)}:{ids.group(2)}".lower(), "name": name})
    else:
        for folder in sorted(Path("/sys/bus/usb/devices").glob("*")):
            try:
                vendor = (folder / "idVendor").read_text().strip()
                product = (folder / "idProduct").read_text().strip()
            except OSError:
                continue        # an interface, not a device
            parts = [(folder / part).read_text().strip() for part in ("manufacturer", "product")
                     if (folder / part).exists()]
            found.append({"usb": f"{vendor}:{product}".lower(), "name": " ".join(parts)})
    return sorted(found, key=lambda d: d["usb"])


# The mount drivers someone with a working Windows setup is likely to have:
# EQMOD, Green Swamp Server and Sky-Watcher's own, as ASCOM registers them.
ASCOM_MOUNT_DRIVERS = {"EQMOD.Telescope": "EQMOD", "ASCOM.GS.Sky.Telescope": "Green Swamp Server",
                       "ASCOM.SkyWatcher.Telescope": "Sky-Watcher's SynScan driver"}


def ascom_drivers(registered=None):
    """Which other mount software is installed (Windows): [] if none, or
    ["ASCOM Platform", "EQMOD", ...]. It reads the registry and changes
    nothing; telescopeyoke does not use ASCOM, and only says what it sees so
    that two programs are not left fighting over one COM port. `registered`
    can stand in for the registry."""
    if registered is None:
        if not WINDOWS:
            return []
        import winreg
        registered = set()
        # ASCOM keeps its list in the 32-bit part of the registry; look in both.
        for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\ASCOM", 0, winreg.KEY_READ | view):
                    registered.add("")
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\ASCOM\Telescope Drivers", 0,
                                    winreg.KEY_READ | view) as drivers:
                    for i in range(winreg.QueryInfoKey(drivers)[0]):
                        registered.add(winreg.EnumKey(drivers, i))
            except OSError:
                pass
    if not registered:
        return []
    return ["ASCOM Platform"] + [name for key, name in ASCOM_MOUNT_DRIVERS.items()
                                 if any(key.lower() == found.lower() for found in registered)]


def serial_ports_matching(match):
    """Every port whose USB adapter's name contains `match`, in order."""
    if not WINDOWS:
        return sorted(glob.glob(f"/dev/serial/by-id/*{match}*"))
    wanted = match.lower()
    try:
        from serial.tools import list_ports
    except ImportError:
        return [device for device, name in windows_ports() if wanted in name.lower()]
    return [p.device for p in sorted(list_ports.comports(), key=lambda p: p.device)
            if wanted in " ".join(filter(None, (p.description, p.manufacturer, p.hwid))).lower()]


def one_serial_port(match, what):
    """The one port matching `match`, or None; two or more is a refusal
    naming them: a mount is never driven through whichever lead came first."""
    found = serial_ports_matching(match)
    if len(found) > 1:
        from interface import Refusal
        raise Refusal("MOUNT_NOT_CONNECTED", f"{len(found)} serial leads match \"{match}\" for the {what} "
                      f"({', '.join(found)}): name its port with --port, or set a serial_match only its lead has.")
    return found[0] if found else None


def serial_port(match):
    """The port of the lead whose USB adapter's name contains `match`, or None."""
    if not WINDOWS:
        ports = sorted(glob.glob(f"/dev/serial/by-id/*{match}*"))
        return ports[0] if ports else None
    wanted = match.lower()
    try:
        from serial.tools import list_ports
    except ImportError:     # before the installer: by the names Windows gives the ports
        return next((device for device, name in windows_ports() if wanted in name.lower()), None)
    for port in sorted(list_ports.comports(), key=lambda p: p.device):
        if wanted in " ".join(filter(None, (port.description, port.manufacturer, port.hwid))).lower():
            return port.device
    return None


def port_user(port):
    """The name of another program that has this serial port open, or None.
    Linux lets two programs open one port, and what one sends the other's
    device hears; Windows refuses the second by itself."""
    if WINDOWS:
        return None
    real = os.path.realpath(port)
    for pid in glob.glob("/proc/[0-9]*"):
        if pid == f"/proc/{os.getpid()}":
            continue
        try:
            if any(os.path.realpath(fd) == real for fd in glob.glob(f"{pid}/fd/*")):
                return Path(pid, "comm").read_text().strip()
        except OSError:         # gone, or another user's
            continue
    return None


FIRST_LEAD, NAMED_LEADS = "/dev/ttyUSB0", "/dev/serial/by-id/*"


def serial_fallback():
    """The port to try when no lead matched. Windows has none: a guessed COM
    port could be anything. Linux has the first USB lead, for a mount's whose name the system has lost, and never one it
    can name: that is known to be something else (31 December 2026: closing the window, with no mount there, sent the
    handset's stop to a focuser's lead)."""
    if WINDOWS or any(os.path.realpath(named) == os.path.realpath(FIRST_LEAD) for named in glob.glob(NAMED_LEADS)):
        return None
    return FIRST_LEAD


def serial_access():
    """Whether this user may open serial ports at all. It says nothing about
    whether the handset's port can be opened."""
    if WINDOWS:
        return OK, "serial access (does not apply: Windows has no dialout group)"
    import grp
    try:
        members = grp.getgrnam("dialout")
    except KeyError:
        return WARN, "no dialout group on this system"
    user = os.environ.get("USER", "")
    if members.gr_gid in os.getgroups() or members.gr_gid == os.getegid():
        return OK, "serial access (dialout group)"
    if user in members.gr_mem:
        return WARN, ("in the dialout group but not yet active: log out and back in, or "
                      "prefix mount commands with: sudo -u $USER -g dialout")
    return FAIL, "not in the dialout group: sudo usermod -aG dialout $USER"


# --- the camera's USB connection --------------------------------------------

def camera_usb_link(match):
    """How fast the camera's USB connection is. Linux lists every USB device
    with its speed; the camera is found by a name set in config.toml."""
    if WINDOWS:
        return WARN, ("camera USB link: speed and power saving cannot be read on Windows. "
                      "If frames are slow or cut off, open the camera and its USB hub in "
                      "Device Manager and, under Power Management, untick \"Allow the "
                      "computer to turn off this device to save power\"")
    match = match.lower()
    for device in Path("/sys/bus/usb/devices").glob("*"):
        product = device / "product"
        if product.exists() and match in product.read_text().lower():
            speed = int((device / "speed").read_text())
            name = {12: "USB 1 full speed: far too slow for a camera", 480: "USB 2 high speed",
                    5000: "USB 3", 10000: "USB 3.1"}.get(speed, "")
            # "auto" lets Linux power the port down when idle, which some
            # astronomy cameras take badly during long sessions.
            control = device / "power" / "control"
            saving = control.exists() and control.read_text().strip() == "auto"
            note = "; USB power saving is on for it" if saving else ""
            return (FAIL if speed < 480 else OK), f"camera USB link: {speed} Mbps ({name}){note}"
    return WARN, "camera USB link: camera not found on USB"


# --- the webcam that photographs the telescope -------------------------------

BUILT_IN = "HP_HD_Camera"


def _webcam_name():
    import config
    return config.hardware().get("webcam", {}).get("device", "")


def _built_in_allowed():
    import config
    return bool(config.hardware().get("webcam", {}).get("built_in", False))


def webcam_on(feature=None):
    """Whether the webcam may be used at all, and for `feature`
    ("watch_moves", "show_picture") when one is named. Every webcam feature
    is off unless [webcam] in config.toml turns it on (19 October 2026: the
    bench rig's picture was on the pages long after the webcam was finished
    with, and the person asked for every webcam feature to be switchable and
    off)."""
    import config
    try:
        settings = config.hardware().get("webcam", {})
    except Exception:       # noqa: BLE001 - an unreadable config.toml turns nothing on (and stops no stop)
        return False
    return bool(settings.get("enabled", False)) and (feature is None or bool(settings.get(feature, False)))


def webcam_device():
    """The webcam to use: on Linux an external one if plugged in, and the
    laptop's own only when the settings allow it (its light coming on
    unnerved visitors, 18 October 2026, and it looks at the room, not the
    telescope); on Windows the one config.toml names. None for none, and
    always None while the webcam is switched off (webcam_on)."""
    if not webcam_on():
        return None
    if WINDOWS:
        return _webcam_name() or None
    cameras = sorted(glob.glob("/dev/v4l/by-id/*-video-index0"))
    external = [c for c in cameras if BUILT_IN not in c]
    if external:
        return external[0]
    if _built_in_allowed():
        return (cameras or ["/dev/video0"])[0]
    return None


def webcam_input():
    """ffmpeg's arguments for reading the webcam, or None if there is none."""
    device = webcam_device()
    if device is None:
        return None
    if WINDOWS:
        return ["-f", "dshow", "-video_size", "1280x720", "-i", f"video={device}"]
    return ["-f", "v4l2", "-input_format", "mjpeg", "-video_size", "1280x720", "-i", device]


def webcam_names():
    """The DirectShow cameras ffmpeg can see (Windows only)."""
    # ffmpeg prints the list on stderr and exits with an error, because
    # "dummy" is not a device: read stderr and ignore the exit code.
    done = subprocess.run(["ffmpeg", "-hide_banner", "-list_devices", "true", "-f", "dshow",
                           "-i", "dummy"], capture_output=True, timeout=20, **QUIET)
    names = []
    for line in done.stderr.decode("utf-8", "replace").splitlines():
        if "(video)" in line and '"' in line:
            names.append(line.split('"')[1])
    return names


def has_webcam():
    """(status, message) for the doctor."""
    if not shutil.which("ffmpeg"):
        return WARN, "ffmpeg not found; the webcam watch will not work"
    if not WINDOWS:
        if not glob.glob("/dev/video*"):
            return WARN, "no webcam; slews will not be photographed"
        if webcam_device() is None:
            return WARN, ("only the laptop's own webcam, which is not used unless the settings allow it "
                          "([webcam] built_in); slews will not be photographed")
        return OK, "webcam and ffmpeg"
    wanted = _webcam_name()
    if not wanted:
        return WARN, ("no webcam named in config.toml ([webcam] device); slews will not "
                      "be photographed")
    try:
        names = webcam_names()
    except (OSError, subprocess.SubprocessError) as error:
        return WARN, f"webcam not checked: {error}"
    if wanted in names:
        return OK, f"webcam ({wanted}) and ffmpeg"
    seen = ", ".join(f'"{n}"' for n in names) or "none"
    return WARN, f'webcam "{wanted}" not found; cameras seen: {seen}'


# --- speech for the focusing aid ---------------------------------------------

# One PowerShell is kept open for the whole run and reads a phrase per line:
# starting one per phrase takes about a second each, so phrases would overlap
# or come out of order. It answers each line once the words have been spoken.
SPEAKER = ("Add-Type -AssemblyName System.Speech; "
           "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
           "while (($l = [Console]::In.ReadLine()) -ne $null) "
           "{ $s.Speak($l); [Console]::Out.WriteLine('.') }")
SPEAKER_COMMAND = ["powershell", "-NoProfile", "-NonInteractive", "-Command", SPEAKER]


class Speaker:
    """Speaks phrases one at a time, in order, without holding up the caller.
    A phrase still waiting when a newer one arrives is dropped: the newest
    focus reading is the only one worth hearing. One being spoken is always
    finished."""

    def __init__(self, command=SPEAKER_COMMAND):
        self.command = command
        self.waiting = queue.Queue(maxsize=1)
        self.thread = None

    def say(self, words):
        if self.thread is None or not self.thread.is_alive():
            # Started on first use, and again if the speaking program died.
            # A daemon thread, and a child that ends when its input closes,
            # so nothing here keeps the program alive after focusing ends.
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
        while True:
            try:
                self.waiting.put_nowait(words)
                return
            except queue.Full:
                try:
                    self.waiting.get_nowait()   # drop the stale phrase
                except queue.Empty:
                    pass

    def _run(self):
        if not WINDOWS:
            # spd-say --wait returns when the phrase has been said, so each
            # one is finished and the next is the newest reading, never a
            # queue of old ones nor one cut off half way (9 November 2026:
            # two readings a second, each cancelling the last, stuttered).
            while True:
                words = self.waiting.get()
                try:
                    subprocess.run(["spd-say", "-r", "20", "--wait", words],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError:
                    return
        try:
            child = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                     **QUIET)
        except OSError:
            return   # no speech on this machine; focusing carries on silently
        while True:
            words = self.waiting.get()
            try:
                child.stdin.write(" ".join(words.split()) + "\n")
                child.stdin.flush()
                if not child.stdout.readline():   # it has gone away
                    return
            except OSError:
                return


_speaker = Speaker()


_AWAKE = []


def stay_awake(why):
    """The computer kept from going to sleep by itself for as long as this process lives; its screen may still go dark. A laptop on its own
    settings sleeps within minutes of the last key pressed, and a telescope goes on tracking. Called from the main thread, which Windows
    asks to last. Whether it is being kept awake."""
    try:
        if WINDOWS:
            import ctypes
            return bool(ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001))        # until further notice | the system
        # cat ends when this process does, as its pipe closes then, and the hold on sleep ends with cat
        _AWAKE.append(subprocess.Popen(["systemd-inhibit", "--what=idle:sleep", "--who=TelescopeYoke", f"--why={why}", "--mode=block", "cat"],
                                       stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True))
        return True
    except (OSError, AttributeError):
        return False


def may_restart(now=None):
    """Whether Windows may restart this computer by itself for an update, in words, or None: not while its person has updates paused."""
    if not WINDOWS:
        return None
    import winreg
    from datetime import datetime, timezone
    what = r"SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired"
    try:
        winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, what).Close()
        return "Windows has an update waiting to restart this computer: restart it now, before the night"
    except OSError:
        pass
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\WindowsUpdate\UX\Settings") as key:
            until = datetime.fromisoformat(str(winreg.QueryValueEx(key, "PauseUpdatesExpiryTime")[0]).replace("Z", "+00:00"))
        if until.timestamp() > (now or datetime.now(timezone.utc).timestamp()) + 86400:
            return None
    except (OSError, ValueError):
        pass
    return ("Windows may restart this computer by itself at night for an update, and the telescope would go on tracking: Settings > Windows Update > "
            "Pause updates, before a night")


def speak(words):
    """Say `words` through the computer's speaker without waiting for it."""
    _speaker.say(words)


# --- sounds for the focusing aid -----------------------------------------------

# Programs that play a WAV file on Linux, the quickest to start first.
PLAYERS = (["pw-play"], ["paplay"], ["aplay", "-q"],
           ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"])


def player():
    """The command that plays a sound file on Linux, or None with none installed."""
    return next((command for command in PLAYERS if shutil.which(command[0])), None)


def play(path):
    """Play a WAV file through the computer's speaker without waiting for it.
    Returns False where nothing can play one."""
    if WINDOWS:
        import winsound
        try:
            # A newer sound cuts off one still playing: the newest reading is the one to hear.
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except RuntimeError:
            return False
        return True
    command = player()
    if command is None:
        return False
    subprocess.Popen(command + [str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def has_sound():
    """(status, message) for the doctor."""
    if WINDOWS:
        return OK, "sounds (Windows' own player) for the focusing aid"
    command = player()
    if command:
        return OK, f"sounds ({command[0]}) for the focusing aid"
    return WARN, ("no sound player found (pw-play, paplay, aplay or ffplay); the focusing aid "
                  "will speak its changes of state but has no click or tone")


def has_speech():
    """(status, message) for the doctor."""
    if WINDOWS:
        if shutil.which("powershell"):
            return OK, "speech (Windows, through PowerShell) for the focusing aid"
        return WARN, "PowerShell not found; the focusing aid will be silent"
    if shutil.which("spd-say"):
        return OK, "speech (spd-say) for the focusing aid"
    return WARN, "spd-say not found; the focusing aid will be silent"


# --- the application in the system's menu -------------------------------------

DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Name={name}
Comment=Plan the night and run the telescope
Exec="{python}" "{script}"{arguments}
Icon={icon}
Terminal=false
Categories=Science;Astronomy;
StartupWMClass=telescopeyoke
"""

SHORTCUT = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:TY_LINK); "
            "$s.TargetPath = $env:TY_TARGET; $s.Arguments = $env:TY_ARGUMENTS; "
            "$s.WorkingDirectory = $env:TY_FOLDER; $s.IconLocation = $env:TY_ICON; "
            "$s.Description = 'Plan the night and run the telescope'; $s.Save()")


def install_launcher(root, python=None, rig=None):
    """Put TelescopeYoke, and its demo, in the applications menu (Linux) or
    the Start Menu (Windows), so it is started like any other program: no
    terminal, its own icon. With `rig`, the one entry that opens that rig.
    Returns the files written."""
    root, python = Path(root), python or sys.executable
    entries = (("TelescopeYoke", ""), ("TelescopeYoke (demo)", " --demo"))
    if rig:
        entries = ((f"TelescopeYoke ({rig})", f" --rig {rig}"),)
    written = []
    if WINDOWS:
        # pythonw runs a program with no console window behind it.
        windowless = Path(python).with_name("pythonw.exe")
        target = str(windowless if windowless.exists() else python)
        menu = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        menu.mkdir(parents=True, exist_ok=True)
        for name, arguments in entries:
            link = menu / f"{name}.lnk"
            values = {"TY_LINK": str(link), "TY_TARGET": target, "TY_FOLDER": str(root),
                      "TY_ARGUMENTS": f'"{root / "scripts" / "app.py"}"{arguments}',
                      "TY_ICON": str(root / "console" / "telescopeyoke.ico")}
            # The values go in by the environment, never into the command's text.
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SHORTCUT],
                           env={**os.environ, **values}, check=True, timeout=60, **QUIET)
            written.append(link)
        return written
    menu = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "applications"
    menu.mkdir(parents=True, exist_ok=True)
    for name, arguments in entries:
        entry = menu / ("telescopeyoke.desktop" if not arguments else
                        f"telescopeyoke-{rig}.desktop" if rig else "telescopeyoke-demo.desktop")
        entry.write_text(DESKTOP_ENTRY.format(name=name, python=python, script=root / "scripts" / "app.py",
                                              arguments=arguments, icon=root / "console" / "telescopeyoke.png"),
                         encoding="utf-8")
        entry.chmod(0o755)
        written.append(entry)
    return written


# --- opening a file for the person to edit ---------------------------------

def open_file(path):
    """Open a file in whatever the system uses for it (a text editor, for
    config.toml), without waiting for it to be closed."""
    if WINDOWS:
        os.startfile(str(path))      # noqa: S606  (the user's own settings file)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# --- asking a running script to end ------------------------------------------

# A script the console started must be able to be asked to end as Ctrl+C
# would, so that it closes the camera properly. On Windows a console event
# can only be sent to a process started in its own group, and what arrives
# is Ctrl+Break, which Python would otherwise treat as "die at once".
# It must share this program's console to receive one, so it is not given
# CREATE_NO_WINDOW as the other helper programs are.
OWN_GROUP = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {}

if WINDOWS:
    import signal
    try:
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    except ValueError:
        pass   # not the main thread: nothing was started this way


def ask_to_end(child):
    """Ask a child started with **OWN_GROUP to stop as Ctrl+C would."""
    import signal
    child.send_signal(signal.CTRL_BREAK_EVENT if WINDOWS else signal.SIGINT)


# --- previews on the web page -------------------------------------------------

def replace_preview(partial, final, patience=1.0):
    """Move a finished preview over the one the web page shows, so the page
    never loads a half-written file. On Windows the move fails while the web
    server has the old file open: try for about a second, then delete the new
    one, keep the old and return False.

    Only for files under web/ that the next frame replaces anyway. Anything
    that would be lost (session records, the drift model, calibration frames)
    must not come through here."""
    if not WINDOWS:
        os.replace(partial, final)
        return True
    give_up = time.monotonic() + patience
    while True:
        try:
            os.replace(partial, final)
            return True
        except PermissionError:
            if time.monotonic() >= give_up:
                break
            time.sleep(0.05)
    try:
        os.remove(partial)
    except OSError:
        pass
    return False


# --- the computer's own state, for the status page ----------------------------

def processor_load():
    """Share of the processor in use, as a percentage, or None if unknown."""
    if WINDOWS:
        return None
    return 100 * os.getloadavg()[0] / (os.cpu_count() or 1)


def temperature():
    """Processor temperature in °C, or None if unknown."""
    zone = Path("/sys/class/thermal/thermal_zone0/temp")
    if WINDOWS or not zone.exists():
        return None
    return int(zone.read_text()) / 1000


# --- whether the camera is plugged in, and has a driver -----------------------

DEVICE_QUERY = (
    "$found = Get-PnpDevice -PresentOnly | Where-Object { $_.FriendlyName -like '*MATCH*' } | "
    "ForEach-Object { [pscustomobject]@{ name = $_.FriendlyName; status = [string]$_.Status; "
    "problem = [int]$_.ConfigManagerErrorCode; driver = [string](Get-PnpDeviceProperty "
    "-InstanceId $_.InstanceId -KeyName DEVPKEY_Device_Service -ErrorAction SilentlyContinue).Data } }; "
    "ConvertTo-Json @($found) -Compress")


def camera_device(match):
    """What the system knows of a plugged-in camera whose name contains
    `match`, before any camera library is involved: {"name", "ready",
    "driver", "detail"}, or None if nothing of that name is plugged in."""
    if WINDOWS:
        if not match.replace(" ", "").replace("-", "").isalnum():
            return None      # the name goes into a command: letters and digits only
        import json
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                               DEVICE_QUERY.replace("MATCH", match)],
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=60, **QUIET)
        try:
            found = json.loads(done.stdout or "[]")
        except ValueError:
            found = []
        if not found:
            return None
        device = found[0]
        ready = device["status"] == "OK" and bool(device["driver"])
        detail = (f"driver {device['driver']}" if ready else
                  f"Windows has no working driver for it (status {device['status']}, "
                  f"problem code {device['problem']})")
        return {"name": device["name"], "ready": ready, "driver": device["driver"], "detail": detail}
    match = match.lower()
    for device in Path("/sys/bus/usb/devices").glob("*"):
        product = device / "product"
        if product.exists() and match in product.read_text().lower():
            return {"name": product.read_text().strip(), "ready": True, "driver": "",
                    "detail": camera_usb_link(match)[1]}
    return None


def plugged(path):
    """Which plugging-in of a serial port this is, or None while it is not there: pulled and put back, it is another, name kept or not."""
    try:
        seen = os.stat(path)
        return seen.st_ino, seen.st_ctime_ns
    except OSError:
        return None
