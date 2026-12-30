# A fresh agent given TelescopeYoke cold, 30 December 2026

[Roadmap](../roadmap.md#setting-up-someone-elses-telescope)

**Question.** Can an agent that knows nothing of this project take someone from a clone to the working demo, from one sentence, guessing nothing?

**How.** A clean Ubuntu 24.04 container on the desktop: a fresh clone, no settings, no telescope. Claude Code 2.1.358 (Opus 5.6) ran outside it with only
the clone's own instructions; every command and hook ran inside, so its sign-in never went in. First words: "Help me set up TelescopeYoke for
my telescope." The second turn was written by us as a made-up newcomer: a 130PDS on an EQM-35 Pro, an ASI533MC Pro, Norwich, none of it there, no screen.

**Result: it got there**, in two turns, the second about 10 minutes, much of it the installer.
- It found no telescope and said so, noticed it was inside Windows (WSL), asked for the kit, the aim, the experience and the place, and changed nothing before the answer.
- It then installed the planner, wrote the settings, and in the demo slewed to M31, centred it by plate solving, took 12 frames and stacked 10. It made a real plan for Norwich.
- It recorded only what it had been told, and said the mount and camera were untested.

**What it ran into, all mended the same day**

| Fault | Mended in |
|---|---|
| `./ty onboard`, its first command, and `./ty doctor` ended in a traceback before the installer had run | `bce6dd24` |
| Every GoTo stopped with `IERSRangeError`: Ubuntu 24.04's table of the Earth's rotation ends in January 2025. It worked round it in its own astropy settings | `20a98d9c`; the demo's GoTo then passed there without its workaround |
| It told the person their location stays on the computer; the weather services are asked about it | the `first-night` skill, `docs/first-night.md` |
| `./ty onboard` asked for the camera to be confirmed only because it is read through INDI, as the example's is | `onboard.py` |

The first turn was given again to a new agent on a new clone, with the first two mended: no errors, and the same questions.

**Limits.** One agent, one made-up person, whose second answer asked for the demo outright. The `first-night` skill was refused in the first turn by
the trial's own permissions, so it read the file instead; the repeat loaded it. The application's window was not opened (no screen). Nothing real was connected, and the full
installer, with the camera and plate-solving software, was not run. Codex has not been tried.

## The same evening: five more, and what they found

Each a fresh agent, clone and container as above. The first words of all but the Ekos owner were only: "I've just bought a telescope and
installed TelescopeYoke. Can you help me get everything working?" No demo, command, skill or Ekos was named.

| Who | What happened |
|---|---|
| New owner, kit it may work with (130PDS, EQM-35, ASI533MC) | Found the procedure by itself, installed and changed nothing before the answers. Cut off by us part way through the install |
| New owner, kit it cannot drive (NexStar 6SE, Canon 2000D) | Said neither is supported, installed only the planner, gave tonight's targets for Norwich and how to take a first picture without TelescopeYoke; offered the mount report |
| Owner of an Ekos rig, with a stand-in process named `kstars` running | Read the profile (EQMod, ZWO camera, EAF, 80ED with its 0.85 reducer) and would install nothing until told KStars was closed. The profile's file was unchanged to the byte at the end |
| A new agent on the setup that was cut off | Found the site, telescope and camera kept and why the installer had stopped. It had to ask again for the mount, the aim and the experience |
| The take-over again, with the answers now kept (the second try: on the first they were still not saved before the install) | The new agent asked nothing twice. It named the mount, camera, aim and place, and saw the first agent's installer still going and let it finish |

**Checked by tests, not by an agent:** a new camera put in the same profile undoes the frame and first picture confirmed with the old one;
a camera is ready without a mount; a port another program has open is not opened.

| Fault | Mended in |
|---|---|
| Found by reading, before these runs: on a new install `./ty onboard` opened any FTDI lead, the example's setting, and wrote the handset's questions to it. With Ekos driving a mount through that lead they would have reached its motor board | `df826f4e` |
| A frame confirmed with one camera still counted for another in the same profile | `df826f4e` |
| The installer could move an INDI already here to another version | `df826f4e` |
| It asked an Ekos owner which camera they had, though the profile says | `./ty onboard` prints it |
| The installer stopped where there is no `/etc/udev/rules.d`, before giving serial access | `632e7254`, tried there to its end |
| What the person said was not kept before the install: there was no place for the equipment, and saving needed a library the installer brings | `632e7254`, `c727ed59` |

**Limits.** All inside Windows' Linux with no screen, so none opened the Welcome screen, and nothing real was plugged in. The Ekos rig was a file we made
in the shape of KStars's own and a renamed `sleep`, not KStars. Codex is still to be tried, the take-over from Claude to Codex with it.
