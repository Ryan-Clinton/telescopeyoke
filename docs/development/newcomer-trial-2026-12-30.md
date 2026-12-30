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
