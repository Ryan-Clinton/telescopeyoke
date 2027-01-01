# TelescopeYoke through N.I.N.A.

31 December 2026. A plan. Built so far: steps 1 and 2, and step 3 (`./ty ninanight`) but for centring and focusing in it. `./ty nina` reads its state, `./ty onboard`, `./ty context` and a chat (`get_nina`) pass it on; it has read a real N.I.N.A. 3.2 with simulated equipment, PHD2 connected and a small sequence running; no real equipment yet. The facts about the plugin are from its source at `0396d9a` (2.2.15.5).

**What it is for.** On Windows most people who image already run their nights with N.I.N.A.: its sequencer focuses, centres, changes
filters, guides through PHD2 and waits for cloud. They keep all of that. TelescopeYoke adds what N.I.N.A. does not do: choosing what the
night is for, rain on the radar, the discovery programmes, and running it by talking to Claude or ChatGPT. It works **through** N.I.N.A.,
as it works through Ekos on Linux, and also reads what N.I.N.A. leaves behind ([the companion](../companion.md)).

| Asked for | Linux | Windows with N.I.N.A. | Neither |
|---|---|---|---|
| Focus | Ekos | N.I.N.A. | by hand, with the spoken aid, or a focuser through Alpaca |
| Centre a target, run the night | our own schedule, Ekos where it is used | the person's own sequence | our own schedule |
| Guide | PHD2 | PHD2, asked by N.I.N.A. | PHD2 |
| Rain, targets, novae, the talk | TelescopeYoke | TelescopeYoke | TelescopeYoke |

Neither is tied to its system: KStars on Windows with INDI on another computer is allowed for. N.I.N.A. is never required.

## How: the Advanced API plugin

[ninaAPI](https://github.com/christian-photo/ninaAPI), MPL-2.0, active (November 2026), for N.I.N.A. 3.2 and later: HTTP and a WebSocket of
events, on port 1888. It gives the equipment and its state, the profile, the image history, focus, filters, centring, guiding, cooling and
parking, and it loads, reads, edits, starts, stops, skips and resets a sequence. It has no pause for a sequence.

Three things in its source decide the design:

1. **No password, and it listens on every network address** (`http://*:1888`). Anyone on the same network can move that telescope. That is
   the plugin's, and there before us. We use it at 127.0.0.1 only, never send a chat to it, and tell the person before they turn it on.
   Whether Windows' firewall keeps others out by default is to be looked at on the test computer.
2. **Loading a sequence replaces the one on the screen.** What is there is read (`/sequence/json`) and kept in a file first, every time.
3. **It does what it is told.** N.I.N.A.'s own checks before a start can be skipped by a parameter; we never skip them. Our limits (20° up,
   40° from the Sun, the hours from the meridian) are not in N.I.N.A., so they are checked for every target over its whole time before a
   sequence is loaded, and `MOTION_LOCKED` refuses a start.

**One owner.** With N.I.N.A. in use, `[mount] link` is `nina`: TelescopeYoke opens no port, camera or wheel itself, and every move is a
request to N.I.N.A. Stop and park go to it too.

**No sequencer of ours.** The person picks one of their own saved sequences as the pattern: their exposures, filters, triggers and cloud
plugins stay as they are, and we change the target and how much of it.

## The other AI connectors

[nina_mcp_server](https://github.com/michelebergo/nina_mcp_server) (MIT) is a fork of
[Nina_advanced_api_mcp](https://github.com/PaDev1/Nina_advanced_api_mcp) (MIT), with about 180 tools, one for nearly every endpoint, in one
8,000-line file. It shows the API can be worked by a chat. We do not use it: it gives the chat each raw command with no limits, permission
or arming between, and it runs beside a desktop client. Ours needs about ten of the calls, behind the permission and arming a chat has
[now](night-from-a-chat.md).

## Steps

1. **Read** its profile (`existing.py`) and its state, from a real N.I.N.A. with ASCOM's simulators. Nothing can move.
   A mount connected for the first time makes N.I.N.A. ask on its screen whose site is right, its own or the mount's, and the plugin's connect call
   hangs until somebody answers (31 December 2026). It is the person's question: tell them to look at N.I.N.A.; a connect that times out is not a broken mount.
2. **`nina.py`**: is it there, what is connected, what is it doing, the last frames. In `./ty onboard`, `context` and the chat.
3. **A night** (`ninanight.py`): tonight's target into a copy of the person's sequence, checked, loaded, started, watched, stopped and parked, on simulators.
   The pattern has one target, slews nowhere else, waits for no hour of its own, parks at its end, and has its slew or centring directly under the target: after
   a slew that failed N.I.N.A. images on, and only skipping that set stops it (its "skip to the end instructions" does not, in 3.2). The plugin
   can't put back the sequence that was open, only show it: one we did not load is replaced only with `--replace`, once the person has saved it.
4. **Onboarding** someone with a working N.I.N.A.: their files and settings the same before and after, but for the plugin they agreed to. Done with Codex on simulators
   (1 January 2027, `set-up-trials-2026-12-31.md`, run 12), on a Windows that was not clean and had the plugin in already; owed on a clean one.
5. **Real equipment** indoors, with someone beside the mount; then a night.

What stays as it was: our own control of a telescope on Windows, spoken focusing and focusers through Alpaca, for people with no N.I.N.A.
