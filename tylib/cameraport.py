"""Where the camera is on USB, and what a capture of its traffic says."""
from pathlib import Path

VENDOR = "16d0"          # the camera's USB vendor (MCS, which Altair's cameras use)
USB = Path("/sys/bus/usb/devices")


def usb_state(root=None, vendor=VENDOR):
    """Where the camera is on USB and how its link is set, read from sysfs
    (nothing needs root): the port (bus-port, as the kernel names it), the
    link speed in Mb/s, its power control ("on": never suspended), and
    whether USB 3 link power states U1 and U2 are in use (the kernel makes
    their files only when they are). None when the camera is not plugged in.
    On 30 October 2026 the same camera lost frames on port 2-5 and kept
    them on 2-1, so every test records which."""
    root = Path(root or USB)
    for here in sorted(root.iterdir()) if root.exists() else []:      # links: glob would skip them
        seen = here / "idVendor"
        try:
            if not seen.exists():
                continue
            if seen.read_text().strip() != vendor:
                continue

            def read(name):
                f = here / name
                return f.read_text().strip() if f.exists() else None
            return {"port": here.name, "mb_s": read("speed"), "product": read("product"),
                    "power_control": read("power/control"),
                    "lpm_u1": read("power/usb3_hardware_lpm_u1"), "lpm_u2": read("power/usb3_hardware_lpm_u2")}
        except OSError:
            continue
    return None


def usb_report(lines, device):
    """What a usbmon text capture (the kernel's usbmon, `Nu` file) says of
    the bulk transfers to and from USB device number `device` on its bus:
    how many were asked for, how many came back and with what status, how
    many were still waiting at the end, and the longest wait between
    completions. A lost frame with requests left waiting means the camera
    never sent it; with no requests at all, nothing asked for it."""
    asked, waiting, done, errors, received, gaps, last = 0, {}, 0, {}, 0, [], None
    for line in lines:
        part = line.split()
        if len(part) < 6 or not part[3][:1] == "B":
            continue
        try:
            kind, bus, dev, endpoint = part[3].split(":")
            when = int(part[1]) / 1e6
            dev = int(dev)
        except ValueError:
            continue
        if dev != int(device):
            continue
        if part[2] == "S":
            asked += 1
            waiting[part[0]] = when
        elif part[2] in ("C", "E"):
            waiting.pop(part[0], None)
            status = part[4]
            if status != "0":
                errors[status] = errors.get(status, 0) + 1
            else:
                done += 1
                if kind == "Bi" and part[5].isdigit():
                    received += int(part[5])
            if last is not None:
                gaps.append(when - last)
            last = when
    return {"asked": asked, "completed": done, "errors": errors, "still_waiting": len(waiting),
            "oldest_waiting_s": round(last - min(waiting.values()), 1) if waiting and last else None,
            "received_mb": round(received / 1e6, 1), "longest_gap_s": round(max(gaps), 1) if gaps else None}
