#!/usr/bin/env python3
"""Check that everything telescopeyoke needs is installed and connected.

    ./ty doctor                  check everything
    ./ty doctor --offline        skip the network check
    ./ty doctor --skip-handset   do not open the mount's serial port
    ./ty doctor --json           the same as data, for programs
    ./ty doctor --report         the check written out to post as a hardware report
    ./ty doctor --report --probe COM7    also ask whatever is on that port what it is

It only looks; nothing is changed and the mount is never moved. The handset
check sends two status questions, so skip it while another command is using
the mount.
"""
import argparse
import glob
import json
import importlib
import shutil
import socket
import sys
import tomllib
from pathlib import Path

import host
import software
from interface import Refusal

import config  # noqa: E402
ROOT = config.ROOT
OK, WARN, FAIL = "ok", "warn", "fail"
MARK = {OK: "✓", WARN: "!", FAIL: "✗"}


def check_python():
    version = ".".join(str(v) for v in sys.version_info[:3])
    if sys.version_info < (3, 11):
        return FAIL, f"Python {version}; 3.11 or newer is needed"
    return OK, f"Python {version}"


def check_libraries():
    missing, libraries = [], [(i["module"], i["name"]) for i in software.items() if i["group"] == "core"]
    for module, package in libraries:
        try:
            importlib.import_module(module)
        except ImportError:
            missing.append(package)
    if missing:
        return FAIL, "Python libraries missing: " + ", ".join(missing)
    return OK, "Python libraries (" + ", ".join(name for _, name in libraries) + ")"


def check_catalogue():
    path = ROOT / "data" / "targets.csv"
    if not path.exists():
        return FAIL, "target catalogue data/targets.csv is missing"
    return OK, f"target catalogue ({sum(1 for _ in path.open(encoding='utf-8')) - 1} objects)"


def check_config(name_site=True):
    """`name_site` False leaves the site's name out: for a report that is posted in public."""
    if _demo():
        return OK, "the example site (demo)"
    import config
    if not config.FILE.exists():
        return WARN, "no config.toml: copy config.example.toml and set your location"
    try:
        site = config.load()["site"]
    except (Exception, SystemExit) as error:   # a typo, or a bad spot name (SystemExit), is reported, not a crash
        return FAIL, f"config.toml cannot be read: {error}"
    example = config.example()["site"]
    if (site["latitude"], site["longitude"]) == (example["latitude"], example["longitude"]):
        return WARN, "config.toml still has the example location"
    return OK, f"config.toml, site \"{site['name']}\"" if name_site else "config.toml, with a location set"


def check_site_for_moves():
    """The mount's limits are worked out for the site: the example's will not do."""
    if _demo():
        return OK, "the example site (demo)"
    import config
    try:
        site = config.load()["site"]
    except (Exception, SystemExit):
        return FAIL, "no site to move from: set your location in config.toml"
    example = config.example()["site"]
    if (site["latitude"], site["longitude"]) == (example["latitude"], example["longitude"]):
        return FAIL, "the example location: mount.py will not move until config.toml has yours"
    return OK, "a site of your own for the mount's limits"


def check_network():
    try:
        socket.create_connection(("api.open-meteo.com", 443), timeout=5).close()
    except OSError:
        return WARN, "weather service unreachable; the report will lack a forecast"
    return OK, "weather service reachable"


def check_restarts():
    """Windows alone: an update that may restart the computer in the night. None elsewhere."""
    why = None if _demo() else host.may_restart()
    return (WARN, why) if why else (OK, "updates paused: Windows will not restart by itself tonight") if host.WINDOWS and not _demo() else None


def check_weather():
    """The rain watch's and cloud mask's own environment: without it no rain
    warning can be given (rain.py says unknown, never dry)."""
    try:
        import rain
    except ImportError as missing:      # before the installer: an answer, not a failure of the check
        return WARN, f"the rain watch waits for the Python libraries ({missing.name} is missing): run the installer first"
    if not rain.WEATHER_PY.exists():
        return WARN, f"no weather environment: no rain warning or cloud mask until {host.WEATHER_INSTALL}"
    if not (Path.home() / ".eumdac" / "tokens").exists():
        return WARN, ("weather environment installed; not signed in to EUMETSAT, so no cloud mask: "
                      "./ty services connect eumetsat, typed by the person at this computer")
    return OK, "weather environment installed, EUMETSAT sign-in kept (./ty rain shows whether data comes)"


def _demo():
    import config
    return config.DEMO


def mount_link():
    """How config.toml says the mount is reached: "handset", "wifi", "eqdir", "alpaca" or "indi"."""
    import config
    return config.hardware()["mount"].get("link", "handset")


def find_serial_port():
    """The mount's lead, or with the Wi-Fi adapter its address; None if not found."""
    import config
    settings = config.hardware()["mount"]
    if mount_link() == "wifi":
        import direct
        return settings.get("address") or next(iter(direct.Udp.find(wait=0.7)), None)
    if mount_link() == "alpaca":
        import alpaca
        return settings.get("address") or next(iter(alpaca.find(wait=0.7)), None)
    return host.serial_port(settings["serial_match"])


def check_serial_access():
    if _demo():
        return OK, "serial access (not needed: the mount is simulated)"
    if mount_link() == "wifi":
        return OK, "serial access (not needed: the mount is reached over Wi-Fi)"
    if mount_link() in ("alpaca", "nina"):
        return OK, f"serial access (not needed: the mount is reached through {'its Alpaca driver' if mount_link() == 'alpaca' else 'N.I.N.A.'})"
    return host.serial_access()


def goto_blocked():
    """Why mount.py would refuse a GoTo on a mount that answers, as a stable
    code, or None: from the direct link's kept state, never a message's
    words. A handset (or the demo) keeps its own setting-up, which
    check_handset reads."""
    if _demo() or mount_link() == "handset":
        return None
    if mount_link() == "nina":
        import ninanight
        try:
            return ninanight.site_blocked()
        except (Exception, Refusal):      # not answering, or no mount in it: check_handset says which, and the mount is not ready
            return None
    if mount_link() == "alpaca":
        return alpaca_blocked()
    if mount_link() == "indi":
        return indi_mount()[0]
    import direct
    try:
        state = json.loads(direct.STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    if not state.get("home"):
        return "HOME_NOT_RECORDED"
    if state.get("dec_sign") is None:
        return "DEC_DIRECTION_UNWATCHED"
    return None


def alpaca_blocked():
    """goto_blocked() for an Alpaca telescope, from what its driver says:
    one mount.py cannot use, or one whose site is not this one's."""
    import alpaca
    import config
    settings = config.hardware()["mount"]
    try:
        client = alpaca.client_from(settings)
        seen = alpaca.describe(client)
    except (Exception, SystemExit):
        return "ALPACA_NOT_ANSWERING"
    if not seen["connected"]:
        # Its geometry and site cannot be read until it is: not known to be
        # ready, though mount.py connects it when used.
        return "ALPACA_NOT_CONNECTED"
    if seen["alignment"] != 2 or seen["system"] not in ("JNow (topocentric)", "J2000"):
        return "ALPACA_NOT_SUPPORTED"
    try:
        site = config.load()["site"]
    except (Exception, SystemExit):
        return "SITE_UNKNOWN"
    problem = alpaca.site_problem(client, site["latitude"], site["longitude"])
    if problem == "SITE_UNKNOWN" and settings.get("alpaca_trust_site"):
        return None
    return problem


def indi_mount():
    """(why a GoTo through INDI's EQMod would be refused, as goto_blocked's
    code, or None; the words). Asks its server only: EQMod owns the EQDIR
    lead, and before it starts nothing else may talk to the board, so the
    port is never opened here and the driver is never told to connect."""
    import config
    import indi
    import indimount
    settings = config.hardware()["mount"]
    where, _, port = str(settings.get("indi_address", indimount.INDI_ADDRESS)).rpartition(":")
    device = settings.get("indi_device", indimount.DEVICE)
    try:
        client = indi.Indi(where or "127.0.0.1", int(port))
    except (OSError, indi.IndiError):
        return "EQMOD_NOT_RUNNING", ("EQMod is not running (the motor board was not asked): with the mount switched "
                                     "on at home, ./ty bg eqmod --kind service -- ./ty indimount serve")
    try:
        if client.get(device, "CONNECTION", "CONNECT") != "On":
            return "EQMOD_NOT_RUNNING", f"INDI answers, but {device} is not connected: ./ty jobs eqmod says why"
        site = config.load()["site"]
        problem = indimount.IndiHandset(client, None, device, (site["latitude"], site["longitude"])).site_problem()
    except (Exception, SystemExit) as error:      # noqa: BLE001 - a Refusal is a SystemExit
        return "EQMOD_NOT_RUNNING", f"{device} not answering through INDI: {getattr(error, 'message', error)}"
    finally:
        client.close()
    if problem:
        return problem, f"{device} connected through INDI; its site is not this one's, {GOTO_REFUSED_WORDS}: ./ty mount settime"
    return None, f"{device} connected through INDI"


GOTO_REFUSED_WORDS = "and GoTo waits for it"


GOTO_NEXT = {"HOME_NOT_RECORDED": "with the mount at home, ./ty mount sethome",
             "DEC_DIRECTION_UNWATCHED": "./ty mount directions, with someone watching the mount",
             "ALPACA_NOT_ANSWERING": "start the driver's Alpaca server; ./ty alpaca status",
             "ALPACA_NOT_CONNECTED": "./ty mount status, which connects the driver (or connect it in its own program)",
             "EQMOD_NOT_RUNNING": "./ty bg eqmod --kind service -- ./ty indimount serve, the mount switched on at home",
             "SITE_UNKNOWN": "set the site in the driver and ./ty mount settime; or alpaca_trust_site = true under "
                             "[mount] if the driver has none to give",
             "ALPACA_NOT_SUPPORTED": "a German equatorial mount giving JNow or J2000 positions is needed",
             "SITE_DIFFERS": "./ty mount settime, which gives the driver this computer's site and clock"}


def goto_next(blocked):
    """What lets a GoTo go again, for goto_blocked's code."""
    if mount_link() == "nina" and blocked in ("SITE_DIFFERS", "SITE_UNKNOWN"):
        import ninanight
        return ninanight.SITE_IN_NINA
    return GOTO_NEXT.get(blocked, "connect the mount first")


def check_alpaca():
    """The mount through its ASCOM driver: what it is, and whether mount.py
    can use it. Reads only (connecting is not moving)."""
    import alpaca
    import config
    try:
        client = alpaca.client_from(config.hardware()["mount"])
        seen = alpaca.describe(client)      # reads only: connecting is left to mount.py
    except (Exception, Refusal) as error:
        return FAIL, f"Alpaca telescope not answering: {getattr(error, 'message', error)}"
    name = seen["name"] or "Alpaca telescope"
    if not seen["connected"]:
        return WARN, (f"{name}: its driver is not connected (another program may have it, or nothing yet); "
                      "mount.py connects it when it is used, and this check reads only")
    if seen["alignment"] != 2:
        return FAIL, f"{name}: not a German equatorial mount (alignment mode {seen['alignment']}); not supported"
    if seen["system"] not in ("JNow (topocentric)", "J2000"):
        return FAIL, f"{name}: positions in {seen['system']}, which mount.py does not understand"
    blocked = alpaca_blocked()
    if blocked == "SITE_DIFFERS":
        return WARN, (f"{name}: its driver's site is not this one, {GOTO_REFUSED_WORDS}; ./ty mount settime "
                      "gives it this computer's site and clock")
    if blocked == "SITE_UNKNOWN":
        return WARN, (f"{name}: its driver does not say its site, {GOTO_REFUSED_WORDS}: {GOTO_NEXT['SITE_UNKNOWN']}")
    return OK, f"{name} ({seen['system']}), tried only on ASCOM's simulator so far"


def check_direct():
    """The mount reached without its handset: what answers, and whether it
    has been told the two things a handset would know. Reads only."""
    import direct
    import config
    import mount
    if mount_link() == "eqdir" and mount.eqmod_serving():
        return WARN, ("motor board not asked: EQMod (./ty indimount serve) has the EQDIR lead, while [mount] link is "
                      "\"eqdir\". For PHD2 set it to \"indi\"; otherwise stop that service")
    where = find_serial_port()
    if not where:
        return FAIL, "motor board not checked: no link to the mount"
    if mount_link() == "eqdir" and (why := not_asked(where)):
        return FAIL, why
    try:
        link = direct.Udp(where) if mount_link() == "wifi" else direct.Serial(where, config.hardware()["mount"].get("baud", 9600))
        try:
            seen = direct.describe(link)
        finally:
            link.close()
    except (Exception, Refusal) as error:      # a Refusal is a SystemExit: it would end the whole check
        return FAIL, f"motor board not answering: {getattr(error, 'message', error)}"
    state = json.loads(direct.STATE_FILE.read_text(encoding="utf-8")) if direct.STATE_FILE.exists() else {}
    board = f"{seen['model']} motor board, firmware {seen['firmware']}"
    if not state.get("home") and seen["position_counts"] != [direct.POWER_ON, direct.POWER_ON]:
        return FAIL, (f"{board}: it has not been told where home is. With the mount at home, "
                      "run ./ty mount sethome")
    if state.get("dec_sign") is None:
        return WARN, (f"{board}: the Dec motor's direction has not been checked, so GoTo is refused. "
                      "With someone watching the mount, run ./ty mount directions")
    return OK, f"{board}, home recorded and Dec direction checked"


def through_nina():
    import ninanight
    try:
        name = ninanight.Driver().get("name")
        if ninanight.site_blocked():
            return WARN, f"mount \"{name}\", through N.I.N.A.: its site is not this one's, {GOTO_REFUSED_WORDS}: {ninanight.SITE_IN_NINA}"
        return OK, f"mount \"{name}\", through N.I.N.A."
    except (Exception, Refusal) as error:      # a Refusal is a SystemExit
        return FAIL, getattr(error, "message", str(error))


def check_serial_lead():
    if _demo():
        return OK, "simulated mount (demo)"
    if mount_link() == "nina":
        return through_nina()
    if mount_link() == "alpaca":
        import alpaca
        import config
        try:
            client = alpaca.client_from(config.hardware()["mount"])
            return OK, f"Alpaca telescope \"{client.get('name')}\" at {client.address}"
        except (Exception, Refusal) as error:      # a Refusal is a SystemExit
            return FAIL, f"Alpaca telescope not reached: {getattr(error, 'message', error)}"
    if mount_link() == "wifi":
        where = find_serial_port()
        if where:
            return OK, f"SynScan Wi-Fi adapter ({where})"
        return FAIL, ("SynScan Wi-Fi adapter not found: join its network (SynScan_WiFi_xxxx), or "
                      "put it on this one and set address under [mount] in config.toml")
    port = find_serial_port()
    lead = "EQDIR lead" if mount_link() in ("eqdir", "indi") else "handset serial lead"
    if not port:
        if host.WINDOWS:
            import config
            seen = ", ".join(f"{device} {name}" for device, name in host.serial_ports()) or "none"
            return FAIL, (f"{lead} not found: is it plugged in, and the mount on? Looked for a COM port named "
                          f"\"{config.hardware()['mount']['serial_match']}\" and saw: {seen}. If yours has another name, "
                          "or is reached another way (Wi-Fi, ASCOM), say so in Settings ([mount] in config.toml)")
        return FAIL, f"{lead} not found (is it plugged in?)"
    return OK, f"{lead} ({Path(port).name})"


def not_asked(port):
    """Why the mount's port is not to be opened by a check, or None. On a new
    install the settings are the example's, and its adapter's name (FTDI)
    fits many a lead that is no handset; and a port another program has open
    (Ekos's mount driver, say) is that program's alone."""
    if check_site_for_moves()[0] != OK:
        return ("a lead is there and was not asked anything: the settings are still the example's, so whose it is "
                "is not known (./ty doctor --probe PORT asks one port, which only reads)")
    user = host.port_user(port)
    return f"not asked: {user} has the mount's lead open" if user else None


def check_handset():
    if _demo():
        return OK, "simulated handset, set up (demo)"
    if mount_link() == "nina":
        return through_nina()
    if mount_link() == "alpaca":
        return check_alpaca()
    if mount_link() == "indi":
        blocked, said = indi_mount()
        return (FAIL if blocked == "EQMOD_NOT_RUNNING" else WARN if blocked else OK), said
    if mount_link() != "handset":
        return check_direct()
    port = find_serial_port()
    if not port:
        return FAIL, "handset not checked: no serial lead"
    if why := not_asked(port):
        return FAIL, why
    try:
        import serial
        with serial.Serial(port, 9600, timeout=2) as s:
            s.write(b"Kx")
            if s.read_until(b"#", 8) != b"x#":
                return FAIL, "handset not answering: is it on and past its start-up screens?"
            s.write(b"h")
            clock = s.read_until(b"#", 16)
    except Exception as error:
        return FAIL, f"handset not reachable: {error}"
    if len(clock) == 9 and clock[5] == 22:
        return FAIL, ("handset not set up since power-on: press ENTER through its "
                      "start-up screens, entering today's date")
    return OK, "SynScan handset answering and set up"


def check_other_mount_software():
    """On Windows, say so if ASCOM or a mount driver such as EQMOD is
    installed: nothing is wrong, but only one program can have the mount's
    COM port at a time. None if there is none, or in the demo."""
    if _demo():
        return None
    found = host.ascom_drivers()
    if not found:
        return None
    import config
    if config.hardware().get("mount", {}).get("link") == "alpaca":
        # Chosen on purpose: the mount is driven through that very driver.
        return OK, (f"{', '.join(found)} installed. The mount is set to go through its ASCOM driver (Alpaca), so "
                    "leave that driver and its Alpaca server running; only nothing else should drive the mount")
    return OK, (f"{', '.join(found)} installed. telescopeyoke does not use ASCOM for the mount here and leaves it "
                "alone; it talks to the mount's COM port itself, so close EQMOD or whatever else has that port first")


def check_program(name, purpose):
    if _demo():
        return OK, f"{name} ({purpose}; not needed in the demo)"
    if shutil.which(name):
        return OK, f"{name} ({purpose})"
    if name.startswith("indi_") and software.in_kstars(name):
        return OK, f"{name} ({purpose}, KStars's own: start your profile in Ekos to use it)"
    return FAIL, f"{name} not found ({purpose})"


def check_solver():
    if _demo():
        return OK, "simulated plate solver (demo)"
    import config
    program = config.solver()["program"]
    if shutil.which(program):
        return OK, f"{Path(program).name} (plate solver)"
    if host.WINDOWS:
        return FAIL, (f"{Path(program).name} not found (plate solver). Install ASTAP's "
                      "command-line program, astap_cli.exe (astap.exe alone is not enough), "
                      "or name it under [solver] program in config.toml. "
                      "Looked on PATH and in " + ", ".join(config.SOLVER_FOLDERS))
    return FAIL, f"{program} not found (plate solver)"


def check_star_database():
    if _demo():
        return OK, "star database (not needed in the demo)"
    import config
    folder = config.solver()["database"]
    if glob.glob(str(Path(folder) / "d20_*")):
        return OK, "ASTAP D20 star database"
    return FAIL, f"ASTAP D20 star database not found in {folder}"


def check_indi_server():
    if _demo():
        return OK, "INDI server (not needed: the camera is simulated)"
    import config
    settings = config.hardware()
    if settings["camera"]["backend"] != "indi":
        return OK, "INDI server not used: the camera is read through the Altair SDK"
    port = settings["indi"]["port"]
    try:
        socket.create_connection(("localhost", port), timeout=2).close()
    except OSError:
        if settings["indi"]["manage_server"]:
            return OK, "INDI server not running; it will be started when needed"
        return FAIL, (f"no INDI server on port {port}: start "
                      f"'indiserver {settings['camera']['driver']}'")
    return OK, f"INDI server on port {port}"


def check_camera_link():
    if _demo():
        return OK, "camera USB link (not needed in the demo)"
    import config
    camera = config.hardware()["camera"]
    # The name the camera gives USB: [camera] usb_match if set; otherwise the
    # profile's model or own name (the 183M is "AA183MPROTEC", which holds
    # "183m"), then "ALTAIR", which the 183C's name holds.
    tried = [camera.get("usb_match"), camera.get("model"), camera.get("name"), "ALTAIR"]
    answer = None
    for match in dict.fromkeys(m for m in tried if m):
        answer = host.camera_usb_link(match)
        if "not found" not in answer[1]:
            return answer
    return answer


def altair_checks():
    """Altair's own checks, or one line saying they wait for the install:
    altair.py needs numpy and astropy, which a fresh computer has not got."""
    try:
        import altair
    except ImportError as missing:
        return [(FAIL, f"the camera's checks wait for the Python libraries ({missing.name} is "
                       "missing): run the installer first")]
    return altair.checks()


def check_alpaca_device(section, kind):
    """An Alpaca device a settings section names: whether its server
    answers and what it says it is. Reads only: never connects it."""
    import alpaca
    import config
    settings = config.hardware().get(section, {})
    if not settings.get("address"):
        return FAIL, f"[{section}] backend = \"alpaca\" has no address: ./ty alpaca find lists the servers"
    try:
        client = alpaca.Client(settings["address"], settings.get("device", 0), kind=kind, timeout=5)
        name, connected = client.get("name"), client.get("connected")
    except (Exception, Refusal) as error:
        return FAIL, f"Alpaca {kind} not answering at {settings['address']}: {getattr(error, 'message', error)}"
    return OK, (f"Alpaca {kind} \"{name or kind}\" at {settings['address']}"
                + ("" if connected else ", not connected yet (opening it connects it)")
                + "; tried only on ASCOM's simulator so far")


def check_camera():
    if _demo():
        import simulator
        if simulator.sky()["unplugged"]:
            return FAIL, "the simulated camera is unplugged (demo): plug it back in on the Demo screen"
        return OK, "simulated camera (demo)"
    import config
    if config.hardware()["camera"]["backend"] == "altair":
        return altair_checks()[-1]
    if config.hardware()["camera"]["backend"] == "alpaca":
        return check_alpaca_device("camera", "camera")
    port = config.hardware()["indi"]["port"]
    try:
        from indi import Indi
        client = Indi(port=port)
        devices = client.devices()
        client.close()
    except OSError:
        if config.hardware()["indi"].get("manage_server"):
            # Started when the camera is opened: not a failure, and not a check
            # of the camera either.
            # Not ready until it has been seen: the server is not a camera.
            return FAIL, ("camera not checked yet: the INDI server starts when the camera is first opened; "
                          "./ty snap opens it and says")
        return FAIL, "camera not checked: no INDI server"
    # The device camera.py would open, by the same rule: a filter wheel or a
    # mount's driver has a CONNECTION too, and is not a camera.
    cameras = [d for d in devices if "Altair" in d or any(name == "CCD_EXPOSURE"
                                                          for dev, name in client.props if dev == d)]
    if not cameras:
        return FAIL, "no camera on the INDI server (is it plugged in?)"
    named = config.hardware().get("indi", {}).get("camera")
    if named:
        return (OK, f"camera: {named}") if named in cameras else \
            (FAIL, f"camera {named} ([indi] camera) is not on the server: {', '.join(cameras)} are")
    if len(cameras) > 1:
        # As camera.py does: two cameras, and none named, is no camera chosen.
        return FAIL, f"{len(cameras)} cameras on the INDI server ({', '.join(cameras)}): name the imaging one " \
                     "as camera under [indi] in config.toml"
    return OK, f"camera: {cameras[0]}"


def check_webcam():
    if _demo():
        return WARN, "no webcam in the demo; slews are not photographed"
    if not host.webcam_on():
        return OK, "webcam switched off in the settings ([webcam] enabled); nothing opens one"
    return host.has_webcam()


def check_speech():
    return host.has_speech()


def check_driver(driver):
    found = check_program(driver, "camera driver")
    if found[0] == FAIL:
        import software
        if named := software.same_make():
            return FAIL, f"{driver} not found; the driver here is called {' or '.join(named)}: put that name as driver under [camera] in config.toml"
    return found


def check_tones():
    return host.has_sound()


def run(offline=False, skip_handset=False, name_site=True):
    """All the checks, as {section: [(status, message), ...]}."""
    import config
    driver = config.hardware()["camera"]["driver"]
    planner = [check_python(), check_libraries(), check_catalogue(), check_config(name_site)]
    if not offline:
        planner.append(check_network())
    if not config.DEMO:
        planner.append(check_weather())
    if restarts := check_restarts():
        planner.append(restarts)
    mount = [check_site_for_moves(), check_serial_access()]
    if skip_handset or mount_link() != "nina":          # through N.I.N.A. there is no lead of ours: its one line is check_handset's
        mount.append(check_serial_lead())
    if not skip_handset:
        mount.append(check_handset())
    mount.append(check_webcam())
    others = check_other_mount_software()
    if others:
        mount.append(others)
    # The camera alone (a frame indoors needs nothing more), then what
    # imaging adds to it: the plate solver and its star database, a
    # 400 MB download no first frame needs.
    if config.DEMO:
        # The pretend camera is the same on every system: no driver, no library.
        camera = [check_camera()]
    elif config.hardware()["camera"]["backend"] == "altair":
        camera = altair_checks()
    elif config.hardware()["camera"]["backend"] == "alpaca":
        camera = [check_camera()]
    else:
        camera = [check_program("indiserver", "INDI"), check_driver(driver),
                  check_indi_server(), check_camera()]
    if config.hardware()["camera"]["backend"] != "alpaca":     # no USB here to look at
        camera.append(check_camera_link())
    imaging = [check_solver(), check_star_database(), check_speech(), check_tones()]
    return {"planner": planner, "mount": mount, "camera": camera, "imaging": imaging}


def ready(results):
    """{section: bool}. Each also needs the planner's basics, and imaging
    the camera."""
    passed = {name: all(status != FAIL for status, _ in checks)
              for name, checks in results.items()}
    mount = passed["planner"] and passed["mount"]
    # Connected is not ready for a GoTo: a direct link refuses every GoTo
    # until a person has watched which way the Dec motor turns.
    goto = mount and goto_blocked() is None
    camera = passed["planner"] and passed.get("camera", True)
    return {"planner": passed["planner"], "mount": mount, "goto": goto, "camera": camera,
            "imaging": camera and passed["imaging"]}


def report(offline=False, skip_handset=False):
    """The check as plain data: what is ready, and each component's state."""
    results = run(offline, skip_handset)
    return {
        "ready": ready(results),
        "components": {section: [{"status": status, "message": message}
                                 for status, message in checks]
                       for section, checks in results.items()},
    }


def words(results):
    """The checks as the lines a person reads."""
    lines = []
    for section, checks in results.items():
        lines.append(section.capitalize())
        lines += [f"  {MARK[status]} {message}" for status, message in checks]
        lines.append("")
    verdict = ready(results)
    return "\n".join(lines + [f"Ready for {section + ':':9} {'YES' if verdict[section] else 'NO'}"
                              + (f" (connected, but a GoTo is refused until this is done: {goto_next(goto_blocked())})"
                                 if section == "mount" and verdict["mount"] and not verdict["goto"] else "")
                              for section in results])


# --- the hardware report --------------------------------------------------------

REPORTS = "https://github.com/Ryan-Clinton/telescopeyoke/issues/new?template=hardware-report.md"
# The mount's model as the handset numbers it, from Sky-Watcher's published
# serial protocol for the SynScan handset.
MODELS = {0: "EQ6", 1: "HEQ5", 2: "EQ5", 3: "EQ3", 4: "EQ8", 5: "AZ-EQ6", 6: "AZ-EQ5"}


def identity(link):
    """(mount model, handset firmware) as the handset gives them, each None
    if it did not say. Two questions from the published protocol; both only
    read, and neither is one the mount acts on."""
    link.write(b"V")
    raw = link.read_until(b"#", 8)
    if len(raw) == 2:
        # An older handset answers in two bytes and then "#". The second byte
        # of version x.35 is itself "#", so the real end is still to come.
        raw += link.read_until(b"#", 1)
    body, firmware = raw[:-1], None
    if len(body) == 6:              # newer: six hexadecimal digits, "042507" for 4.37.07
        try:
            firmware = "{}.{:02d}.{:02d}".format(*(int(body[i:i + 2], 16) for i in (0, 2, 4)))
        except ValueError:
            pass
    elif len(body) == 2:
        firmware = f"{body[0]}.{body[1]:02d}"
    link.write(b"m")
    code = link.read_until(b"#", 2)[:-1]
    model = None
    if len(code) == 1:
        model = MODELS.get(code[0], f"model number {code[0]} (not one this project knows)")
    return model, firmware


def gives_position(link):
    """Whether the handset answers "where are you pointing?" in the shape
    expected. Only whether: the answer itself would say roughly where on
    Earth the mount is, so it is not kept."""
    import re
    link.write(b"e")
    return bool(re.fullmatch(rb"[0-9A-F]{8},[0-9A-F]{8}#", link.read_until(b"#", 18)))


def handset_identity():
    """Ask the handset, or the demo's pretend one, what it is and whether it
    gives its position: (model, firmware, True or False). (None, None, None)
    if there is no handset to ask or it does not answer."""
    try:
        if _demo():
            import simulator
            link = simulator.SimulatedHandset()
            return (*identity(link), gives_position(link))
        port = find_serial_port() if mount_link() == "handset" else None
        if not port or not_asked(port):
            return None, None, None
        import serial
        with serial.Serial(port, 9600, timeout=2) as link:
            return (*identity(link), gives_position(link))
    except Exception:       # a report with a gap in it is better than no report
        return None, None, None


BAUDS = (9600, 115200)      # a motor board on an EQDIR lead; one with a USB socket of its own


def probe(port):
    """Ask whatever is on one serial port what it is, in the two languages
    this project speaks: the SynScan handset's, then the motor board's (the
    one EQMOD speaks, at each usual speed). Every question only reads, and
    the first answer ends it, so a handset is never sent the motor board's
    words. It is only ever done to a port a person has named. Returns lines
    for the report."""
    import serial
    try:
        with serial.Serial(port, 9600, timeout=2) as link:
            link.write(b"Kx")
            if link.read_until(b"#", 8) == b"x#":
                model, firmware = identity(link)
                return [f"a SynScan handset answered at 9600 baud: mount {model or 'not given'}, "
                        f"firmware {firmware or 'not given'}, position {'given' if gives_position(link) else 'not given'}"]
    except Exception as problem:
        return [f"the port could not be opened: {getattr(problem, 'message', problem)}"]
    import direct
    lines = ["no SynScan handset answered at 9600 baud"]
    for baud in BAUDS:
        try:
            link = direct.Serial(port, baud)
            try:
                seen = direct.describe(link)
            finally:
                link.close()
        except (Exception, Refusal) as problem:
            lines.append(f"no motor board answered at {baud} baud ({getattr(problem, 'message', problem)})")
            continue
        return lines + [f"a motor board answered at {baud} baud in the language EQMOD speaks: model {seen['model']}, "
                        f"firmware {seen['firmware']}, {seen['counts_per_turn']} counts per turn, "
                        f"{'moving' if any(seen['moving']) else 'not moving'}"]
    lines.append("no motor board answered")
    return lines + lx200(port)


def lx200(port, opener=None):
    """Ask, last, as an LX200-family mount would be asked (ZWO's AM mounts,
    OnStep, Meade): its product name and firmware, two questions that only
    read (docs/mounts.md). Asked only when nothing answered as a SynScan
    handset or a motor board, so neither is sent these words."""
    if opener is None:
        import serial
        opener = lambda: serial.Serial(port, 9600, timeout=2)    # noqa: E731
    try:
        with opener() as link:
            answers = []
            for question in (b":GVP#", b":GVN#"):
                getattr(link, "reset_input_buffer", lambda: None)()
                link.write(question)
                answers.append(link.read_until(b"#", 64).rstrip(b"#").decode("ascii", "replace").strip())
    except Exception as problem:
        return [f"no LX200-family answer ({getattr(problem, 'message', problem)})"]
    product, firmware = answers
    if product and product.isprintable():
        return [f"an LX200-family mount answered at 9600 baud: product {product}, firmware {firmware or 'not given'} "
                "(not yet supported: docs/mounts.md)"]
    return ["no LX200-family answer at 9600 baud", "nothing on this port answered in any language this project knows"]


def system():
    """The operating system in words, with nothing that names the computer or its owner."""
    import platform
    if host.WINDOWS:
        return f"Windows {platform.release()} ({platform.version()})"
    try:
        name = platform.freedesktop_os_release()["PRETTY_NAME"]
    except (OSError, KeyError, AttributeError):
        name = platform.system()
    return f"{name} ({platform.system()} {platform.release()}, {platform.machine()})"


def source():
    """Which copy of the code this is: a release's zip, or a git checkout and its commit."""
    import subprocess
    if not (ROOT / ".git").exists():
        try:
            tag, commit = (ROOT / "RELEASE").read_text(encoding="utf-8").split()[:2]
            return f"release {tag} (commit {commit[:7]})"
        except (OSError, ValueError):
            # A zip of main from GitHub, or 0.4.1 and earlier: not a known release.
            return "a zip with no release record (an older release, or a download of the newest code)"
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True, timeout=10, **host.QUIET).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        commit = ""
    return f"a git checkout at {commit}" if commit else "a git checkout"


def config_rig():
    import config
    return config.RIG


def hardware_report(offline=False, skip_handset=False, probe_port=None):
    """The check written out for someone else to read: what the computer is,
    what the mount says it is, and every check. It only looks, as the check
    does, and nothing is moved. The site's name and the home folder are left
    out, since it is for posting in public."""
    # Not agent.VERSION: that needs the libraries, and this is run before them too.
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    link = {"handset": "a serial lead to the SynScan handset", "wifi": "the SynScan Wi-Fi adapter (no handset)",
            "eqdir": "an EQDIR lead (no handset)", "indi": "INDI's EQMod driver, on an EQDIR lead", "nina": "N.I.N.A., by its Advanced API plugin"}.get(mount_link(), mount_link())
    lines = ["### telescopeyoke hardware report", "",
             f"- telescopeyoke {version} ({source()}), Python {'.'.join(str(v) for v in sys.version_info[:3])}",
             f"- System: {system()}",
             f"- Mount reached by: {'the demo (a pretend mount)' if _demo() else link}"]
    if config_rig():
        lines.append("- One of several rigs on this computer")
    if not skip_handset and (_demo() or mount_link() == "handset"):
        model, firmware, position = handset_identity()
        lines += [f"- Mount, as the handset names it: {model or 'not given'}",
                  f"- Handset firmware: {firmware or 'not given'}",
                  f"- Position: {'the handset gives it (left out of this report)' if position else 'not given'}"]
    if not _demo():
        ports = host.serial_details()
        lines.append(f"- Serial ports seen: {len(ports) or 'none'}")
        lines += ["  - " + ", ".join(filter(None, (p["device"].rsplit("/", 1)[-1], p["description"],
                                                  p["maker"] and f"made by {p['maker']}", p["usb"] and f"USB {p['usb']}")))
                  for p in ports]
    if probe_port:
        lines.append(f"- Asked {probe_port} directly what it is (questions that only read):")
        lines += [f"  - {line}" for line in probe(probe_port)]
    lines += ["", "```", words(run(offline, skip_handset, name_site=False)), "```", "",
              "Nothing was moved to make this report, and it leaves out where you are. Add what you",
              f"tried and what happened, then post it: {REPORTS}"]
    return "\n".join(lines).replace(str(Path.home()), "~")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--offline", action="store_true", help="skip the network check")
    ap.add_argument("--skip-handset", action="store_true",
                    help="do not open the mount's serial port")
    ap.add_argument("--json", action="store_true", help="answer in JSON (see schemas/)")
    ap.add_argument("--report", action="store_true",
                    help="write the check out to post as a hardware report; your location is left out")
    ap.add_argument("--need", default="planner", metavar="PARTS",
                    help="which must be ready for success, comma-separated from planner, mount, imaging "
                         "(default planner)")
    ap.add_argument("--probe", metavar="PORT",
                    help="with --report: ask whatever is on this serial port (COM7, /dev/ttyUSB0) what it "
                         "is, as a handset and then as a motor board. Only reads; close EQMOD first")
    args = ap.parse_args()
    need = [part.strip() for part in args.need.split(",") if part.strip()]
    if not need or set(need) - {"planner", "mount", "goto", "camera", "imaging"}:
        ap.error("--need takes planner, mount, goto, camera and imaging, comma-separated")

    if args.json:
        import interface
        result = interface.run("doctor", lambda: report(args.offline, args.skip_handset))
        if result["ok"]:
            # ok, the exit code and "needed" say the same thing: whether every
            # part asked for is ready, not only that the check ran.
            result["data"]["needed"] = need
            missing = [part for part in need if not result["data"]["ready"][part]]
            if missing:
                result["ok"] = False
                result["errors"].append(interface.error("NOT_READY", f"Not ready: {', '.join(missing)}. "
                                                        "The failing checks are in data."))
        sys.exit(interface.emit(result))
    if args.probe and not args.report:
        ap.error("--probe goes with --report")
    if args.report:
        print(hardware_report(args.offline, args.skip_handset, args.probe))
        return
    results = run(args.offline, args.skip_handset)
    print("telescopeyoke system check\n")
    print(words(results))
    print("\nNo telescope? Everything can be tried with --demo: ./ty tonight --demo")
    sys.exit(0 if all(ready(results)[part] for part in need) else 1)


if __name__ == "__main__":
    main()
