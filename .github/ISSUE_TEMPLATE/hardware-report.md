---
name: Hardware compatibility report
about: Tell us what happened when you tried telescopeyoke on your equipment, working or not
title: "Hardware report: "
labels: hardware-report
---

A report is useful even if you moved nothing: what the doctor found on your
equipment is worth having by itself.

**The report**

Run `./ty doctor --report` (on Windows `.\ty doctor --report`, or `python doctor.py --report` in release 0.4.2), or
press "Write a hardware report" on the application's Doctor screen, and paste
what it writes here. It says what the computer is, what the handset says the
mount is, and every check. It leaves out your location and moves nothing.

```
paste here
```

If the mount is not driven by a SynScan handset (an EQDIR lead, an EQStar,
anything you normally use through EQMOD), close EQMOD and add the port:
`./ty doctor --report --probe COM7` (on Windows `.\ty`, or `python doctor.py` in 0.4.2). It asks that port what it is and
tells it to do nothing.

**Equipment it cannot see for itself**

- Mount (as sold, for example "HEQ5 Pro"):
- Connection (which lead or adapter):
- Camera:
- Telescope (focal length):

**What worked** (tick what you tried and it worked; leave blank what you did not try)

- [ ] The demo (`./ty app --demo`)
- [ ] Planner (`./ty tonight`)
- [ ] `./ty doctor` reports ready for mount
- [ ] Mount status (`./ty mount status`): reads the position, moves nothing
- [ ] A move checked without making it (`./ty mount goto NAME --dry-run`)
- [ ] Zenith and home (`./ty mount zenith`, `./ty mount home`)
- [ ] GoTo (`./ty mount goto NAME`)
- [ ] Camera frames (`./ty snap`)
- [ ] Plate solve (`./ty solve`)
- [ ] GoTo with centring (`./ty mount goto NAME --solve`)
- [ ] Stacking (`./ty shoot`)

**Notes**

Anything that needed changing in `config.toml`, anything that behaved oddly,
and anything that went wrong.

**Credit**

If your equipment goes into the table in docs/hardware.md, may your GitHub name go
beside it? (yes / no)
