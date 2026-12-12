# Hardware manuals

The owner's rig's manuals, gathered 12 December 2026. They are in `manuals/`, which git ignores (the
makers' copyright; the repository is public). Read the maker's own word before designing a step or
saying what a device can or cannot do.

| Device | In `manuals/` |
|---|---|
| EQ3 Pro mount | `skywatcher-eq3-2-eq4-eq5-mount-with-telescope.pdf` (the EQ3-2 mount and a Newtonian on it: assembly, balance, polar scope), `skywatcher-neq3-eq5-mount.pdf` |
| SynScan handset | `synscan-v4-hand-control.pdf`, `skywatcher-synscan-v5-hand-control.pdf`, `skywatcher-tips-improving-alignment-accuracy.pdf` |
| SynScan Wi-Fi adapter, app | `skywatcher-synscan-wifi-adapter.pdf`, `skywatcher-synscan-app-manual-2023.pdf` |
| Protocols (`mount.py`, `direct.py`) | `skywatcher-motor-controller-command-set.pdf` (the motor board, EQDIR), `skywatcher-synscanserialcommunicationprotocol_version33.pdf` (the handset's serial commands), `skywatcher-synscan_app_protocol_20250930.pdf` |
| 150P | `skywatcher-how-to-collimate-a-reflector.pdf`; no 150P manual is published (the EQ3-2 manual covers the tube) |
| 0.9x coma corrector | nothing published: f/4-f/6 Newtonians, 0.9x (a 750 mm f/5 becomes 675 mm f/4.5) |
| Altair Hypercam 183M PRO TEC, GPCAM | no PDF manual exists. `altair-help-articles.txt`: Altair's 78 help articles (gain table, Ultra Low Noise and Full Well modes, HCG factors, flats ADU, dew on TEC windows, backfocus). `altaircam-sdk-api-60.31589.html`: the SDK's API document; `altaircam.h`: the full C header (INDI's copy) |
| Starlight Xpress USB filter wheel | `sx-standard-filter-wheel.pdf` (Starlight Xpress's own handbook), `sx-usb-filter-wheel-review-flo.pdf` |
| SVBONY SV241 (plain) | `svbony-sv241-notes.md`: its figures from the maker's manual (no PDF to be had) |

What they changed on 12 December 2026: Ultra Low Noise stays off (Altair: for scientific use, heavy on
USB, not for amateur rigs). Altair puts a 12-bit camera's flats at about half the range (2089 ADU);
`calibrate.flat_exposure` aims at 0.4 of it, also normal.
