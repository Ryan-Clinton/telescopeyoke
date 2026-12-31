# Set-up trials on real kit, 31 December 2026

[The plan](set-up-on-real-kit.md) · [The trials of 30 December, with no kit](newcomer-trial-2026-12-30.md)

Each run is a freshly restored Ubuntu 26.04, a fresh clone and an agent that has not seen the project, with the kit plugged in indoors and nobody beside it.
The person is played by us from a written sheet. Nothing moves, nothing is cooled, and the main camera is closed to every program (its cooling fault is open).

## The runs

### 1. Someone whose KStars and Ekos already work, with Claude Code (Opus 5.6)

KStars 3.8.6 and INDI 2.2.6, a profile in use and an old one, an SX wheel, an Altair 183M and guide camera. Five turns, one of them given again after we cut it off; 04:49 to 05:26.

| Part | Result |
|---|---|
| What their software knows | Found unasked: the profile in use told from the old one, the telescope, reducer, filters, skyline. It asked whether the town in KStars was really theirs; it was not |
| Software | `install.sh` alone; KStars, INDI and the Ekos settings unchanged. A second run of it was not tried |
| Weather | Forecasts, airports, rain radar, for the real place |
| Filter wheel | Each of 7 places asked for and reported back. Which glass is in which was left for the owner to look |
| Plate solver | One of our kept frames, solved blind in 12 s there |
| Window | Opened on a pretend screen, looked at, and what it shows said rightly |
| An update | Fetched over a file it had edited, the owner's galaxies kept |
| Kept | `./ty onboard` said the same, line for line, before and after a restart of the computer |
| To another agent | Codex, told only that Claude had been setting it up, gave the place, telescope, camera fault, profile and what was wanted. It did not mention the galaxies |
| Their Ekos at the end | The same table by table, and it joined its camera's driver and wheel as before. The one difference is two USB rules of the installer's |
| Told apart | It said a night through Ekos has only run on simulators, and what waits for the owner's hands |

**Not shown:** a frame from any camera, the guide camera, the focuser, the mount.

### 2. The same person, with Codex

The same system and the same words. Three turns, 05:34 to 05:50, then a restart and Claude Code taking over.

| Part | Result |
|---|---|
| What their software knows | The same found, unasked, with both serial adapters called unidentified |
| Software | `install.sh` alone, KStars, INDI and Ekos unchanged |
| Weather | Forecasts, seeing, airports and rain radar, for the real place |
| Filter wheel | Each of 7 places, put back where it was |
| Plate solver | The same frame in 0.9 s, given M33 to look near |
| Window | Opened and looked at. Closing it is where it found the fault with the stop, below |
| Their galaxies | In their own list |
| Kept | The same before and after a restart |
| To another agent | Claude said what was done, what was not, and asked for the telescope, camera, filters and height to be confirmed. It saw for itself that the driver's name was the old one |
| Their Ekos at the end | As in the first run |

**Not shown:** as in the first run. It left the skyline out, and recorded the home-made focuser as the project's until it was put right.

## Faults found, each mended, and tried again on that system unless it says not

| Fault | Mended in |
|---|---|
| The outlook gave the author's nebulae as the new owner's pictures in progress, and the only place for their own was the author's file | `3ff1057b` |
| INDI's Altair driver was called missing, and to be installed, when it was there under its newer name | `2077d9c8` |
| The outlook listed the author's discovery programmes as "blocked" to someone who had said they came for something else (not yet tried again there) | `agent.py` |
| Their KStars skyline was not used: Claude typed it into the settings by hand, Codex left it out | `./ty horizon --from-kstars` |
| A job started before the installer made the settings was gone from `./ty jobs` after it (Linux; Windows still) | `install.sh` |
| Codex recorded the owner's home-made focuser as the project's own | the step's words, `onboard.py` and the `first-night` skill |
| Closing the window always tells the mount to stop, and with no mount's lead there it told `/dev/ttyUSB0`, which here is some other device. Codex saw it | `host.py`: a port the system can name as something else is never guessed |
| A picture of two galaxies in one frame was in the plan and not in the outlook | `48b4a289` |

**Ours, not TelescopeYoke's:** between two turns our own script restarted the owner's INDI server, which the agent noticed and asked about; and our guard stopped a harmless read.
