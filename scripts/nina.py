#!/usr/bin/env python3
"""What N.I.N.A. is doing, by its Advanced API plugin. It only looks.

    ./ty nina               is it there, what is connected, the sequence, the last picture
    ./ty nina --json

The plugin's calls that move, start or change something are GETs like the
ones that read (/equipment/mount/park is one), so a call is made only when
it is in READS. The plugin has no password and answers the whole network:
it is only ever asked on this computer (docs/development/nina.md). Written
from its source at 2.2.15, and first read a real N.I.N.A. 3.2 on 31 December
2026, with simulated equipment.
"""
import argparse
import http.client
import json
import subprocess
import sys
from pathlib import Path

import host
import interface

PORT = 1888          # the plugin's own default
READS = {
    "version": "/version",
    "nina": "/version/nina?friendly=true",
    "camera": "/equipment/camera/info",
    "mount": "/equipment/mount/info",
    "focuser": "/equipment/focuser/info",
    "filter wheel": "/equipment/filterwheel/info",
    "guider": "/equipment/guider/info",
    "sequence": "/sequence/json",
    "last picture": "/image-history",
    "pictures": "/image-history?count=true",
    "events": "/event-history",
    "settings": "/profile/show?active=true",        # the person's site is in it: only phd2_address reads it, and passes on one address
}
EQUIPMENT = ("camera", "mount", "focuser", "filter wheel", "guider")
# Everything it can have connected, by the plugin's own names, the mount first: what was connected is connected again in this order (ninanight.open_again).
DEVICES = ("mount", "camera", "filterwheel", "focuser", "rotator", "guider", "flatdevice", "dome", "switch", "safetymonitor", "weather")
READS.update({f"{one} choices": f"/equipment/{one}/list-devices" for one in DEVICES}, profiles="/profile/show")
# What is passed on of each device. Never the whole answer: the mount's holds the person's site.
FIELDS = {
    "camera": ("Name", "IsExposing", "Temperature", "TemperatureSetPoint", "CoolerOn", "CoolerPower", "Battery"),
    "mount": ("Name", "TrackingEnabled", "AtPark", "AtHome", "Slewing", "Altitude", "TimeToMeridianFlip"),
    "focuser": ("Name", "Position", "IsMoving", "Temperature"),
    "filter wheel": ("Name", "SelectedFilter"),
    "guider": ("Name", "State"),
}
PICTURE = ("Filename", "TargetName", "Filter", "ExposureTime", "Gain", "Stars", "HFR", "RmsText", "Temperature", "Date")


def ask(what, port=PORT, timeout=None):
    """The plugin's answer to one of READS, or None where it says it has none.
    OSError when nothing answers."""
    line = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout or (20 if what.endswith("choices") else 5))      # it looks for devices to list them
    try:
        line.request("GET", "/v2/api" + READS[what])
        said = json.loads(line.getresponse().read())
    except (http.client.HTTPException, ValueError) as odd:
        raise interface.Refusal("INVALID_REQUEST", f"What answers on port {port} is not N.I.N.A.'s Advanced API "
                                                   f"({type(odd).__name__}).") from None
    finally:
        line.close()
    if not isinstance(said, dict) or "Success" not in said:
        raise interface.Refusal("INVALID_REQUEST", f"What answers on port {port} is not N.I.N.A.'s Advanced API.")
    return said.get("Response") if said["Success"] else None


def steps(tree, inside=()):
    """The sequence's steps, flat and in order: (name, its status, the sets it is inside)."""
    for one in tree or []:
        if not isinstance(one, dict) or "Name" not in one:       # the first entry is the global triggers
            continue
        if "Items" in one:
            yield from steps(one["Items"], (*inside, str(one["Name"]).removesuffix("_Container")))
        else:
            yield str(one["Name"]), str(one.get("Status", "")).upper(), inside


def running_sets(tree):
    """The names of the sets that say they are running, outermost first."""
    for one in tree or []:
        if isinstance(one, dict) and "Items" in one and str(one.get("Status", "")).upper() == "RUNNING":
            return [str(one.get("Name")).removesuffix("_Container"), *running_sets(one["Items"])]
    return []


def sequence(tree):
    """How far the sequence on N.I.N.A.'s screen has got."""
    if tree is None:
        return {"loaded": False}
    found = list(steps(tree))
    now = [{"step": name, "in": list(inside)} for name, status, inside in found if status == "RUNNING"]
    if not now and (sets := running_sets(tree)):
        # Between two steps: a dither, a refocus or a meridian flip is none of the listed steps, and only the sets round it say they run.
        now = [{"step": "between steps (a dither, a refocus or a flip)", "in": sets}]
    return {"loaded": bool(found), "running": bool(now), "now": now, "steps": len(found),
            "finished": sum(status == "FINISHED" for _, status, _ in found),
            "failed": [name for name, status, _ in found if status == "FAILED"]}


LATELY = 6
UNSAID = ("CoolerPower", "Battery", "Gain")      # -1 where the camera does not say


def said(info, fields):
    """The figures N.I.N.A. really gives: not NaN, which it sends as a word, nor its -1."""
    return {k: info[k] for k in fields if info.get(k) not in (None, "", "NaN") and info[k] == info[k]
            and not (k in UNSAID and info[k] == -1)}


def device(name, info):
    if not isinstance(info, dict) or not info.get("Connected"):
        return {"connected": False}
    kept = said(info, FIELDS[name])
    if isinstance(kept.get("SelectedFilter"), dict):
        kept["SelectedFilter"] = kept["SelectedFilter"].get("Name")
    return {"connected": True, **kept}


def never_came(port):
    """Exposures whose picture the camera never gave: since the sequence began, in a row by now, and among the last LATELY. N.I.N.A. waits a minute for each, then goes
    on to the next as if nothing were wrong, and its list of steps does not say (1 January 2027: a camera stopped answering, and every one after was lost). In a row is
    not enough to go by: each picture is saved up to a minute after it came, in among later losses, and a camera that lost 7 of 12 never lost three "in a row"
    (2 January 2027)."""
    count, lately = {"pictures": 0, "in_a_row": 0}, []
    try:
        for one in ask("events", port) or []:
            what = one.get("Event")
            if what == "SEQUENCE-STARTING":
                count, lately = {"pictures": 0, "in_a_row": 0}, []
            elif what == "IMAGE-SAVE":
                count["in_a_row"] = 0
                lately.append(0)
            elif what == "CAMERA-DOWNLOAD-TIMEOUT":
                count = {k: n + 1 for k, n in count.items()}
                lately.append(1)
    except (OSError, AttributeError, interface.Refusal):        # an older plugin: nothing is said of it
        pass
    return {**count, "lately": sum(lately[-LATELY:])}


def report(port=PORT):
    """Everything above in one answer. N.I.N.A. not being there is an answer, not a fault."""
    try:
        plugin = ask("version", port)
    except OSError:
        return {"answers": False}
    last = ask("last picture", port)
    last = last[0] if isinstance(last, list) and last else None
    return {"answers": True, "plugin": plugin, "nina": str(ask("nina", port) or "").strip() or None,
            "equipment": {name: device(name, ask(name, port)) for name in EQUIPMENT},
            "sequence": sequence(ask("sequence", port)),
            "never_came": never_came(port),
            "last_picture": said(last, PICTURE) if last else None}


# What its person presses, as N.I.N.A. 3.2 shows it (1 January 2027). The two questions at the end stop everything until they are answered.
PUT_IN = ("To put the plugin in, in N.I.N.A.: Plugins (left) > Available > Advanced API (the list is by name) > Install, then the same button, now "
          "'Requires restart'.",
          "Windows' firewall then asks about N.I.N.A.: Cancel keeps it to this computer.",
          "Their latitude and longitude go under Options > General > Astrometry, if they are not there. Then connect the camera and the mount under "
          "Equipment; asked whether to synchronise the site, 'From N.I.N.A. to Mount' (no night is started on a mount set to another place).")


def lines(data):
    if not data["answers"]:
        return ["N.I.N.A.'s Advanced API does not answer on this computer: N.I.N.A. is closed, or the plugin is not in it.", *PUT_IN]
    out = [f"N.I.N.A. {data['nina']}, Advanced API {data['plugin']}"]
    for name, one in data["equipment"].items():
        said = ", ".join(f"{k} {v}" for k, v in one.items() if k not in ("connected", "Name"))
        out.append(f"  {name}: " + (f"{one.get('Name', 'connected')}{': ' + said if said else ''}" if one["connected"]
                                    else "not connected"))
    seq, gone = data["sequence"], data.get("never_came") or {}
    if not seq["loaded"]:
        out.append("  sequence: none open")
    else:
        now = ", ".join(" > ".join([*one["in"], one["step"]]) for one in seq["now"]) or "not running"
        out.append(f"  sequence: {now}; {seq['finished']} of {seq['steps']} steps finished"
                   + (f"; FAILED: {', '.join(seq['failed'])}" if seq["failed"] else "")
                   + (f"; pictures the camera NEVER GAVE: {gone['pictures']}, {gone['lately']} of the last {LATELY}" if gone.get("pictures") else ""))
    if data["last_picture"]:
        out.append("  last picture: " + ", ".join(f"{k} {v}" for k, v in data["last_picture"].items()))
    return out


def phd2_address(port=PORT):
    """Where the PHD2 that N.I.N.A. guides with answers (host:port), or None."""
    guider = (ask("settings", port) or {}).get("GuiderSettings") or {}
    host_name, number = guider.get("PHD2ServerUrl"), guider.get("PHD2ServerPort")
    return f"{host_name}:{number}" if host_name and number else None


# Asked of Windows' firewall itself (a read, by anybody): the rules for programs coming in on the network connected now that N.I.N.A.'s port falls
# under. A service's own rules are not for it. Allow wins where nothing blocks, and so does a firewall that is off.
FIREWALL = """$p = New-Object -ComObject HNetCfg.FwPolicy2; $now = $p.CurrentProfileTypes; $on = $true
foreach ($one in 1, 2, 4) { if (($now -band $one) -and -not $p.FirewallEnabled($one)) { $on = $false } }
$r = @($p.Rules | Where-Object { $_.Enabled -and $_.Direction -eq 1 -and ($_.Profiles -band $now) -and $_.Protocol -in 6, 256 -and -not $_.serviceName -and
 (-not $_.ApplicationName -or $_.ApplicationName -like '*\\nina.exe') -and (-not $_.LocalPorts -or $_.LocalPorts -eq '*' -or ($_.LocalPorts -split ',') -contains 'PORT') })
if (-not $on) { 'open' } elseif ($r | Where-Object { $_.Action -eq 0 }) { 'closed' } elseif ($r) { 'open' } else { 'closed' }"""
CLOSE_IT = ('New-NetFirewallRule -DisplayName "N.I.N.A. Advanced API: this computer only" -Direction Inbound -Protocol TCP -LocalPort {port} -Action Block')


def open_to_others(port=PORT, run=subprocess.run):
    """Whether another computer on this network can reach the plugin, which has no password and moves the telescope: True, False, or None
    where it cannot be told. It listens on every address and has no setting for that, so only the firewall decides. The laptop beside the
    test computer read it through Windows' usual "allow" for N.I.N.A. (1 January 2027)."""
    if not host.WINDOWS:
        return None
    try:
        said = run(["powershell.exe", "-NoProfile", "-Command", FIREWALL.replace("PORT", str(port))], capture_output=True, text=True, timeout=30,
                   stdin=subprocess.DEVNULL, **host.QUIET).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return {"open": True, "closed": False}.get(said)


def network_lines(is_open, port=PORT):
    if not is_open:
        return []
    return [f"  OPEN TO THE NETWORK: any computer or phone on this network can move this telescope through N.I.N.A.'s plugin (port {port}), with no password.",
            "    Some people want that, to work N.I.N.A. from a phone. To keep it to this computer, in PowerShell opened as administrator:",
            "    " + CLOSE_IT.format(port=port)]


def doing(going=None):
    """The lines above where N.I.N.A. is running on this computer, else none. For onboarding and the briefing,
    which a slow or broken N.I.N.A. must not stop."""
    if not any(words and Path(words[0]).name.lower() in ("nina", "nina.exe") for _, words in (host.processes() if going is None else going)):
        return []
    try:
        said = report()
        return lines(said) + (network_lines(open_to_others()) if said["answers"] else [])
    except (OSError, interface.Refusal) as odd:
        return [f"N.I.N.A. is running and could not be read ({odd})"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=PORT, help=f"the plugin's port on this computer ({PORT} unless changed in N.I.N.A.)")
    ap.add_argument("--json", action="store_true", help="answer in JSON on stdout (see schemas/)")
    args = ap.parse_args()

    def go():
        said = report(args.port)
        return {**said, "open_to_network": open_to_others(args.port)} if said["answers"] else said
    data = interface.main("nina", go, args.json)
    print("\n".join(lines(data) + network_lines(data.get("open_to_network"), args.port)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
