"""GB-05 on EQMod's own simulator: what EQMod does with a guide pulse (the kind
PHD2 sends through INDI) during a GoTo, during the park, and while parked.
A qualification measurement: no mount, no serial port."""
import sys
import time
sys.path.insert(0, "scripts")
import config            # noqa: E402
import indimount         # noqa: E402
import mount             # noqa: E402

site = config.example()["site"]
server, client = indimount.simulated(say=print)
D = indimount.DEVICE


def said(since):
    return [m for m in client.messages[since:] if m]


def pulse(label):
    n = len(client.messages)
    before = client.get(D, "TELESCOPE_TIMED_GUIDE_NS")
    try:
        client.set(D, "TELESCOPE_TIMED_GUIDE_NS", TIMED_GUIDE_N="3000")
        sent = "accepted by the client"
    except Exception as problem:        # noqa: BLE001
        sent = f"refused: {problem}"
    client.pump(1.0)
    state = client.props.get((D, "TELESCOPE_TIMED_GUIDE_NS"), {}).get("state") if hasattr(client, "props") else None
    print(f"{label}: pulse {sent}; property before {before}; state now {state}; driver said {said(n)}")


try:
    hand = indimount.IndiHandset(client, lambda: mount.true_sidereal(site), site=(site["latitude"], site["longitude"]))
    hand.simulation_ok = True
    hand.set_site(site["latitude"], site["longitude"])
    ra = (mount.true_sidereal(site) - 30) % 360
    hand._goto(ra, 40.0)
    client.pump(0.5)
    print("GoTo started; slewing:", hand._slewing())
    pulse("during the GoTo")
    while hand._slewing():
        client.pump(0.5)
    print("GoTo ended at", hand.pointing())
    client.pump(4)
    pulse("tracking after the GoTo")
    client.pump(4)
    n = len(client.messages)
    hand._set("TELESCOPE_PARK", PARK="On")
    client.pump(0.5)
    print("park started; state", hand._state("TELESCOPE_PARK"))
    pulse("during the park")
    while hand._state("TELESCOPE_PARK") == "Busy":
        client.pump(0.5)
    print("parked:", hand.parked(), "at", hand.pointing())
    pulse("while parked")
    client.pump(4)
    print("after the pulse while parked:", hand.pointing())
    print("all driver lines since the park:", said(n))
finally:
    client.close()
    server.terminate()
