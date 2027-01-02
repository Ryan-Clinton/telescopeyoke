# TelescopeYoke through N.I.N.A.

31 December 2026, brought up to date 1 January 2027. Built so far: steps 1 and 2, and step 3 (`./ty ninanight`, `[mount] link = "nina"` and a chat's night). `./ty nina` reads its state, `./ty onboard`, `./ty context` and a chat (`get_nina`) pass it on; it has read a real N.I.N.A. 3.2 with simulated equipment, PHD2 connected and a small sequence running; no real equipment yet. The facts about the plugin are from its source at `0396d9a` (2.2.15.5).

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
   Windows' firewall does not keep others out once N.I.N.A. has been allowed through it, as its usual question offers: another computer read the plugin on
   the test computer (1 January 2027). The plugin has no setting for which addresses it listens on, so a firewall rule is the way to close it. `./ty nina` and
   onboarding look, say so, and give the one command; it is the person's to run, as some work N.I.N.A. from a phone through that same door.
2. **Loading a sequence replaces the one on the screen.** What is there is read (`/sequence/json`) and kept in a file first, every time.
3. **It does what it is told.** N.I.N.A.'s own checks before a start can be skipped by a parameter; we never skip them. Our limits (20° up,
   40° from the Sun, the hours from the meridian) are not in N.I.N.A., so they are checked for every target over its whole time before a
   sequence is loaded, and `MOTION_LOCKED` refuses a start.

**One owner.** With N.I.N.A. in use, `[mount] link` is `nina`: TelescopeYoke opens no port, camera or wheel itself, and every move is a
request to N.I.N.A. Stop and park go to it too. `ninanight.Driver` answers as an Alpaca telescope does, so `mount.py`'s limits, motion lock and one-owner rule
stand over it unchanged, and so do the emergency park, the night's end and the watch over a telescope left tracking (`nightorder.Hold`). Home is N.I.N.A.'s park,
a centring is N.I.N.A.'s own plate solving, and the camera is warmed by N.I.N.A. A GoTo is refused while its sequence runs. Nothing is started in N.I.N.A. unless this is set,
since without it that watch could not stop the mount.

**No sequencer of ours.** The person picks one of their own saved sequences as the pattern: their exposures, filters, triggers and cloud
plugins stay as they are, and we change the target and how much of it.

**Two ways to run a night.**
- *Targets chosen here* (`run TARGET`, or a chat's prepare_night and start_night, which make one `run` a target): each goes into a copy of the saved sequence
  set as `[nina] pattern`. Every hour of it is checked first, which is why that pattern has one target and waits for no hour of its own.
- *The person's own sequence* (`run --as-it-is`, or a chat's run_nina_sequence): started just as it is open in N.I.N.A., with any number of targets, sets in sets,
  filters, triggers, waits and plugins. Nobody can say beforehand when each target comes, so each has only to come inside the limits at some time in the next
  half day, and the watch keeps the limits as it runs. It is parked at its end if it does not park itself.

A sequence is known as ours by everything the plugin lists of it but its progress, so one the person has edited is theirs, and is not replaced unasked. The plugin does not
list every setting of every step: an edit to one it leaves out is not seen.

When N.I.N.A. itself is lost part way, its mount goes on tracking and nothing here can reach it. What was connected and the profile are kept as each run begins, so:
- **it crashed or was killed under a run**: after 45 s it is opened again in that profile, its equipment connected, and the target begun again for the time left, once. Only on a mount that
  says it is still tracking: one that does not may have lost its power, and its place. A person's own sequence (`--as-it-is`) cannot be put back, so the mount is parked;
- **Windows restarted under a night**: the ten-minute guard opens it and connects it the same way. Under a standing arming the night then goes on; armed for one night, its person is told. The
  guard runs only once somebody is signed in to Windows;
- **its person closed it** (N.I.N.A.'s own log ends with everything let go): it is left closed, and that is said. Then, or where it will not open or connect, a park says NOT parked until
  somebody opens it and connects the mount.

A camera that has not given three of its last six pictures is disconnected and connected again with the sequence stopped for it, which then goes on, once a run; its person is told, and told again if it goes on. Never one being
cooled: disconnecting it stops its cooler at once, so that stays theirs.

A stop leaves the mount where it was stopped, with the watch over its limits; only a sequence that ends by itself is parked for the person.

Pausing a night waits for the target that is running to end, as the plugin has no pause.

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
   The place has to be right: a GoTo and a night are both refused while the mount in N.I.N.A. is set to another place than `config.toml`'s, as its driver
   chooses its side of the pier by it. They put theirs under Options > General > Astrometry, connect the mount again and answer 'From N.I.N.A. to Mount'
   (1 January 2027: a simulated mount stood in Sussex for an owner in Belfast, the check called it ready, and a night would have been started on it).
2. **`nina.py`**: is it there, what is connected, what is it doing, the last frames. In `./ty onboard`, `context` and the chat.
3. **A night** (`ninanight.py`): tonight's target into a copy of the person's sequence, checked, loaded, started, watched, stopped and parked, on simulators.
   The pattern has one target, slews nowhere else, waits for no hour of its own, parks at its end, and has its slew or centring directly under the target: after
   a slew that failed N.I.N.A. images on, and only skipping that set stops it (its "skip to the end instructions" does not, in 3.2). The plugin
   can't put back the sequence that was open, only show it: one we did not load is replaced only with `--replace`, once the person has saved it.
4. **Onboarding** someone with a working N.I.N.A.: their files and settings the same before and after, but for the plugin they agreed to. Done with Codex on simulators
   (1 January 2027, `set-up-trials-2026-12-31.md`, run 12), on a Windows that was not clean and had the plugin in already; then on a clean one (run 14), its person putting the plugin in from what they were told; and with Claude Code on a clean one (run 15), its unattended run started after midnight.
5. **Real equipment** indoors, with someone beside the mount; then a night. Begun 1 January 2027 with a real camera and the simulated mount
   ([validation](../validation.md#1-january-2027-a-real-camera-in-nina-the-mount-simulated)).
   N.I.N.A. finds the stars in each picture before it saves it, so its pictures reach the disk after the sequence has ended; and a picture the camera never gives is
   waited for a minute, then passed over. Both are in its `/image-history?count=true` and `/event-history`, and not in its list of steps.

What stays as it was: our own control of a telescope on Windows, spoken focusing and focusers through Alpaca, for people with no N.I.N.A.
