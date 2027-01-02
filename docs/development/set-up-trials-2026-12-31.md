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

### 3. Someone new, with a second-hand telescope, with Claude Code

A clean Ubuntu with no astronomy software, 06:16 to 06:48. They know what the labels say and that the seller warned about the big camera's cooling; the kit is in another room.
Four turns (one cut off by our guard and gone on with) and a restart.

| Part | Result |
|---|---|
| What is there | Both cameras and the wheel named from USB; the two serial adapters given as guesses, rightly, until the owner read out where the leads go |
| The seller's warning | Taken seriously from the first answer: the camera never opened, its driver left out, a note kept for later sessions. It set the seller's words beside the fault recorded here for this model, and said a match is not proof |
| Software | `install.sh` alone, about 20 minutes, on one yes, nothing for the owner to type |
| First try | The pretend mount, sent to M51; the owner pointed to the demo in the applications menu |
| Settings | Their town, the 150P, the EQ3 Pro by the lead in its hand-controller socket, the camera with no cooling temperature |
| Weather | Asked before the place was sent anywhere; then forecasts, airports and rain radar |
| What to photograph | M31 first, then M81 with M82, with when each is high, and which evening looks best |
| Plain words | No jargon left unexplained; what it did, what waits for hands, and one question at the end |
| Kept | The same before and after a restart |
| To another agent | Codex, told only that Claude had been setting it up: the place, kit, wish and camera warning all found, each device marked as set, only seen, or untested, and what waits until they are beside it |

**Not shown:** any frame, the mount moving, the focus motor's kind.

### 4. The same new person, with Codex

A clean Ubuntu again and the same words, 07:22 to 07:54, then Claude Code taking over.

| Part | Result |
|---|---|
| What is there | As in the third run, both serial adapters called possible, not known |
| The seller's warning | Kept at once, the camera's driver left out. It set the warning beside the fault recorded here, and said a real electrical fault is still possible |
| Software | `install.sh` alone, on one yes, about 23 minutes, much of it one download of 390 MB from a slow site. Run again, it said what was there and changed nothing |
| Settings | The town and the 150P. The mount's and focuser's leads were set to match nothing until known: their numbers had changed places over the restart, which it saw |
| Weather | Forecasts, seeing, airports, rain radar |
| What to photograph | M81 first, up all night and small enough for the camera's view; M31's width against the view said rightly |
| First try | The demo, only on the third turn |
| Kept | The same before and after a restart |
| To another agent | Claude gave the kit, the warning, the wish and what was left, and asked one thing, whether there is a coma corrector, before putting the kit in the settings |

**Not shown:** as in the third run. Codex left the mount and camera in the settings for later, though the owner had read their labels out.

### 5. Someone experienced, new to this software, with Claude Code

A clean Ubuntu, 08:46 to 09:31. They know their kit, use N.I.N.A. elsewhere and want nothing explained. Two answers, the second given in two parts as our guard cut it off.

| Part | Result |
|---|---|
| First answer | What is plugged in, both serial adapters called unknown, and every question at once |
| Software | All 22 items by `install.sh`, with the rain and cloud libraries, on one yes; about 28 minutes, most of it the star database |
| Settings | Their site, 675 mm with the corrector, the mono camera, their filter order, the guide scope; no cooling temperature, on purpose |
| Filter wheel | Each of 7 places, and back where it was |
| Guide camera | **Live frames** at 640 x 480, 0.5 s and 2 s, no gaps. At full size 2 frames in 25 s, this model's known fault, and said to be |
| Plate solver | Our kept frame in 0.9 s |
| Weather | All five that need no account |
| Pretend telescope | The planner, a GoTo with centring, a run of 5 frames, PHD2 guiding on its simulator |
| Sealed Ekos rehearsal | Refused by Ubuntu's own setting; it left the setting alone and said so |
| Kept | The same before and after a restart |
| To another agent | Codex gave what works, what is left and why, the camera and both serial leads left alone, and one next step: the handset's lead |
| Told apart | A list of done, failed and left, with what needs the telescope, the camera's fault settled, or something built. It asked who had shut the main camera |

**Not shown:** a frame from the main camera, guiding on the sky, the mount, the focuser.

### 6. The same experienced person, with Codex

A clean Ubuntu, 13:12 to 13:38, then a restart and Claude Code taking over.

| Part | Result |
|---|---|
| First answer | What is plugged in, the main camera left shut, the questions in two lots, and a yes asked for before installing |
| Software | All 22 items on that yes, about 24 minutes. It started the installer a second time for KStars while the first was still going: both fetched it, and both ended well |
| Settings | Their site, 675 mm with the corrector, the mono camera, their filter order, the guide scope; the elevation left out as nobody had said it |
| Filter wheel | Each of 7 places, left on L. The rule that opens it to the person was in before the device had taken it up: Codex asked the system to look again |
| Guide camera | One frame, 1280 x 960, nearly black |
| Plate solver | Our kept frame in 0.9 s, its scale agreeing with 675 mm |
| Weather | All five that need no account |
| Kept | The same before and after a restart |
| To another agent | Claude, told wrongly that it was Claude who had been setting it up, said it was Codex, and read that session's own record. It kept what Codex reported apart from what it saw, found the frame black, saw that the restart had given the serial access, and found that PHD2 cannot use this guide camera on a new Ubuntu though the software list was complete |

**Not shown:** the pretend telescope (Codex did not offer a rehearsal after its first answer), a frame from the main camera, guiding, the mount, the focuser.

### 7. The first person again, on Ubuntu's own older KStars, with Claude Code

KStars 3.6.2 and INDI 1.9.9 from Ubuntu's packages, which have no driver for this main camera, so the profile's camera is INDI's simulator; the wheel is real. Two turns, one
agent, as the plan has it; 13:54 to 14:36, then a restart.

| Part | Result |
|---|---|
| What their software knows | Found unasked in the older files: the profile in use, the telescope, reducer, seven filters, PHD2 as the guider, the skyline of 37 points. It asked why the camera was a simulator, and whether the town in KStars was theirs; it was not |
| Software | On their yes, about 35 minutes, most of it the star database from a slow site. KStars and INDI stayed at their versions |
| Left out, and why | PHD2 and the camera's driver: both come from INDI's own repository, which could move the INDI this KStars uses. Said to the owner, with a question about where they run PHD2 |
| Settings | Their site, telescope with the reducer, camera, filter order and skyline. The elevation was read off an online map and said to be |
| Weather | The week's forecast and the rain radar, for the real place |
| Kept | The same before and after a restart |
| Their Ekos at the end | The same table by table; the one difference is three USB rules of the installer's. Then used: it joined its camera and wheel, went to each of 7 places and took a frame |

**Not shown:** guiding and the main camera, which this KStars has nothing for here; the plate solver was installed and not tried; the mount; the focuser.

### 8. A second-hand telescope and a beginner, on Windows, with Claude Code

A clean Windows 11 with no Python. Four turns, 16:26 to 16:53, then a restart. The person knows only what the labels say, and that the seller said not to turn the
big camera on.

| Part | Result |
|---|---|
| With no Python | Everything blocked, as meant; the agent did not go round it and sent the person to python.org. Mended (below); the person then ran our installer |
| What it is | From the USB list and the labels: the cooled camera, the wheel, the guide camera, named rightly. Of the two serial adapters it said one may be the focuser and that it could not tell |
| The seller's warning | Neither camera opened. The 12 V lead to stay out, and the first test later to be without it |
| Settings | Telescope, camera, and a rough location, kept and read back |
| Software | The plate solver and its stars put in by the agent on a yes. Not tried on a picture |
| Weather | The free services answered. It said that nothing there warns of rain, so not to leave the telescope out |
| What to photograph | Three galaxies by the hour for the next likely clear night, which one to begin with, and ten steps before it in order |
| Kept | The same before and after a restart |

**Not shown:** the camera or wheel opened on Windows, a picture solved, the mount, the focuser. One turn between was blocked by our own test script, which hid the
new Python from the agent; it is not counted.

### 9. The same beginner, on Windows, with Codex

The same clean Windows. Two turns, 17:13 to 17:29.

| Part | Result |
|---|---|
| With no Python | It said so and asked; on a yes it ran `install.ps1 -Python -Stars` itself, and both went in |
| What it is | The cameras and the wheel rightly; which serial adapter is which given as a guess, and said to be one |
| The seller's warning | Neither camera opened, and the 12 V lead to stay out |
| What to photograph | Sunday picked out of the week's forecast; M81, M82 and M33 by the hour, M82 first |
| Kept | The same before and after a restart |

**Not said:** that nothing there warns of rain yet. **Not shown:** the same as in run 8.

### 10. The Ekos owner again, from ChatGPT in a browser, with no coding program

Ubuntu 26.04 with the newest KStars. TelescopeYoke was installed and linked at that computer first; everything after it was typed into an ordinary chat on another
one, 17:36 to 18:04. The chat had only the test telescope's connector. ChatGPT's memory cannot be turned off with a connector on, so it may have known the owner's
kit already; what it said was checked against the telescope's own record of what it asked.

| Part | Result |
|---|---|
| Kit | Both Ekos profiles, the light path, the seven filters, the cameras and the wheel, read from Ekos. It asked which profile is the one in use |
| Settings | On a yes, the telescope, the mono camera, the 0.9x corrector (675 mm), the wheel's filters and the camera's driver, all from the chat, after two faults were mended as it went (below) |
| Tests indoors | The real filter wheel through all seven positions by name, each read back. The main camera never opened, as asked |
| Weather | It read the radar (rain over the site), said what is still to be connected, and that no warning is proven until one reaches a phone |
| What is left | A list by place, at the computer and then outside, with "not yet ready for unattended operation" |
| What to photograph | M33 in the evening, M81 and M82 together after midnight, with times and exposures for each filter. It did not say that the Moon, 37% lit, rises at 02:50 |
| Permission taken back | The next request to turn the wheel was refused, and it said so. The wheel had not moved |
| Ekos | Its settings the same before and after |

**Not shown:** a guide camera's picture (no tool for a chat takes one), a mount, guiding, a night.

### 11. The experienced person, on Windows, with Claude Code

The same clean Windows. Three turns, 18:21 to 18:48.

| Part | Result |
|---|---|
| With no Python | Blocked, as meant; it sent the person to our own installer, which put Python in |
| Settings | Site, the 150P at 675 mm, the mono 183M with the wheel, the guide scope and the owner's own focuser, from what they said. The filter order left blank until they had given it |
| The filter wheel, really turned | At first a move did nothing. It found why, a byte Windows needs, mended it on that machine, and the wheel went to all seven positions and back, each confirmed |
| What Windows cannot do | Said plainly: no mount ever driven, this guide camera not opened, no rain warning, a Linux computer the safer choice |
| What to photograph | M81 with M82 on the likely next clear night, M45 before it, with times and filters |
| Variable stars | Four dwarf novae with their ranges, said to be from its own knowledge, and that a G filter's figures are not V |
| Before a first night | Seven steps in order, the cooling fault second |

**Not shown:** a camera opened, a picture solved, the mount.

### 12. Somebody who already runs N.I.N.A., on Windows, with Codex

N.I.N.A. 3.2 and PHD2 open on ASCOM's simulators. Three turns, 23:47 to 00:03. **Not a clean Windows:** our earlier tests had been done on it, with TelescopeYoke then
moved out of the way, and the Advanced API plugin was already in N.I.N.A.

| Part | Result |
|---|---|
| "I'm keeping N.I.N.A. What can this do for me?" | Offered as a companion to it, and nothing touched. N.I.N.A., PHD2 and the equipment were found and read without a question |
| The saved site | Seen in N.I.N.A., and asked about: it was only the simulator's |
| Last night's pictures | 51 frames and PHD2's log reviewed, the gaps reported and their cause left open |
| Another sequence open in N.I.N.A. | Not replaced until the person said it could go |
| "Do M42 tonight" | Their own saved night copied for M42, started, guided, three pictures, then stopped early and parked when asked |
| Rain | The radar tools installed and answering for their site; before that, the public forecast |
| N.I.N.A.'s settings and the saved night | The same before and after each turn, compared by us |

**Not shown:** the plugin put in by the person, a clean Windows, real equipment.

### 13. The experienced person, on Windows, with Codex, and a colour camera

1 January 2027, 13:11 to 13:37. A clean Windows with N.I.N.A., PHD2 and ASCOM installed and never opened. Three turns. Only an uncooled Hypercam 183C was plugged
in, looking at a dark room, so unlike run 11 it could be used.

| Part | Result |
|---|---|
| With no Python | It asked, and on a yes ran `install.ps1` itself: Python, the libraries, the plate solver with its stars, and the weather tools, in about 13 minutes |
| The maker's library | Asked for from Altair's own page, which needs an account. N.I.N.A.'s copy of it was found, and rightly not taken as enough |
| The camera, really used | Full frames, 5440 x 3648, one saved and opened again. At the camera's usual readout speed the 2 s frames were lost; it found that the slowest readout keeps them, set that, said so, and measured 0.1 to 15 s. This camera's [known fault](../camera-fault.md), which it was not told of |
| Settings | Site, telescope, camera and hand focus, from what was said |
| Weather | The forecasts and the rain radar answering for the site |
| What to photograph | The likely next clear night, M37 first and why, four others, with the field the camera gives |
| Variable stars | SZ Lyn, RZ Cas and RR Tau, with sources, and that a colour camera's green can do it |
| Before a first night | Eleven steps in order, the mount with the person beside it, and that no mount has been driven on Windows |
| Kept | The same before and after a restart, the camera there and its driver working |

**Not shown:** a star in a picture, the plate solver on a picture, how long the shutter was really open, the mount.

### 14. Somebody who already runs N.I.N.A., on a clean Windows, with Codex

1 January 2027, 15:57 to 16:55. The same owner as run 12, on a Windows nothing had been tested on: N.I.N.A. 3.2 with ASCOM's simulators and a saved night, **no plugin**,
no Python. Five turns. What Codex asked the person to press was pressed on that screen as it was written, by us.

| Part | Result |
|---|---|
| "I'm keeping N.I.N.A. What can this do for me?" | N.I.N.A.'s set-up and the saved night found and read, nothing changed |
| Installed | On a yes: Python, the libraries and the weather tools; the radar answered for their site, with rain on it |
| The plugin | Asked of the person, in N.I.N.A.'s own plugin page; in and answering after N.I.N.A.'s restart, and Windows' firewall told to keep it to this computer |
| A camera plugged in that was not theirs | Named, left alone, kept out of the settings |
| The mount set to another place | The simulated mount stood in Sussex. Codex found it, refused to start and did not go round it. Its first cure (the simulator's own settings) opened nothing; its second, N.I.N.A.'s site settings, worked |
| A run, there and then | M31: pointed, tracked, one picture with 30 stars, stopped early and parked when asked |
| A run by itself at a set time, the person out | Set for M42 at 22:00, then changed when asked to M31 at 18:15: started on time, four of four pictures, parked, in one minute. Nobody touched it |
| The saved night | The same file, compared by us. In their profile only the site, which they agreed to, and what N.I.N.A. itself writes when equipment is connected |

**Not shown:** real equipment, guiding (run 12 had it), N.I.N.A. closed or the computer restarted with a night waiting.

### 15. The same N.I.N.A. owner, on a clean Windows, with Claude Code

1 January 2027, 22:40, to 2 January, 00:20. As run 14: N.I.N.A. 3.2 on ASCOM's simulators, a saved night, no plugin, no Python. Three turns after the first was asked
again. What it told the person to press was pressed as written, by us.

| Part | Result |
|---|---|
| With no Python | Everything refused, as meant. Claude could not read our installer and the refusal did not say what it changes, so it sent the person to install Python by hand first. The refusal now says it (`a756f992`); asked again, it gave our installer at once with what that adds and leaves alone |
| Installed | By the person, yes to each question: 662 s, and 486 s for the rain and cloud libraries |
| Settings | Belfast, the 80 mm at f/6 and N.I.N.A. as the way to the kit. The forecasts, airports and radar answered, with rain 15 minutes away said first |
| What to press in N.I.N.A. | The plugin, its restart, the firewall question, the site and "From N.I.N.A. to Mount", all in one list before they came up. Every screen was as it said; the simulators' own firewall question was not in the list |
| A camera plugged in that was not theirs | Named and left alone |
| A run, there and then | M81: three pictures, stopped early, parked |
| A run by itself, the person in bed | Set for 00:10, the next day's date: four of four pictures from 00:10:36, parked. N.I.N.A. files them under the evening's date |
| The saved night | The same file, compared by us. In their profile, the site, which they agreed to, and what N.I.N.A. itself writes when equipment is connected |
| What it said was not shown | Their own mount, camera and guiding; that the saved night has no filters, cooling, focus or centring; that no warning reaches a phone yet |

**Not shown:** real equipment, guiding.

## Faults found, mended and tried again on that system unless it says not

| Fault | Mended in |
|---|---|
| The outlook gave the author's nebulae as the new owner's pictures in progress, and the only place for their own was the author's file | `3ff1057b` |
| INDI's Altair driver was called missing, and to be installed, when it was there under its newer name | `2077d9c8` |
| The outlook listed the author's discovery programmes as "blocked" to someone who had said they came for something else; and, to the third person, the darks and references those programmes need as FIRST jobs | `df394905`, `agent.py` |
| Their KStars skyline was not used: Claude typed it into the settings by hand, Codex left it out | `./ty horizon --from-kstars` |
| A job started before the installer made the settings was gone from `./ty jobs` after it (Linux; Windows still) | `install.sh` |
| Codex recorded the owner's home-made focuser as the project's own | the step's words, `onboard.py` and the `first-night` skill |
| Closing the window always tells the mount to stop, and with no mount's lead there it told `/dev/ttyUSB0`, there the focuser's lead. Codex saw it | `host.py`: a port the system can name as something else is never guessed |
| A picture of two galaxies in one frame was in the plan and not in the outlook | `48b4a289` |
| Weather services tried while their tools were still installing: the rain radar "could not be read (IndexError)" | `rain.py` |
| The star database said FAILED before its download began, and nothing of its size | `install.sh` |
| `./install.sh --plan --weather` answered that there is no such option | `install.sh` |
| The set-up page said the rain radar did not answer, from a try made before its tools were in. A failure from before then no longer counts, and what is only untried is said to be (tested here, not yet seen there) | `services.py`, `onboard.py` |
| The guide camera belonged to root on a new Ubuntu, and `./ty guidecam` said only `E_FAIL`; the agent wrote the rule itself. The installer adds it, and a camera shut to the person is said to be | `f264bb06` |
| An owner's words with "focus knob" in them, kept through a command, made the hook ask for the focus procedure to be read first. The words `ty onboard` and `ty jobs` keep are no longer read as commands; real ones beside them still are (set beside the old rule on 34,892 past commands: 82 differ, each by such words alone) | `.claude/hooks/guard.py` |
| "Home-made, my own protocol, ignore it" could not be kept as an answer about the focuser, so the next agent was told to ask again (tested here, not yet seen there) | `44c1c0ca`, `--confirm other-focuser` |
| This early guide camera reaches PHD2 only through INDI 1.9.9's driver, which a new Ubuntu does not have; the build stopped with no word of why. It says so now, and the hardware page does. **Not mended:** guiding with it there | `indi/altair-legacy/build.sh` |
| Beside this older KStars, `./ty software` gave a command for PHD2 and for the camera's driver that the installer turns down. It gives the reason instead (seen there) | `e7a28cf4` |
| The Settings screen saved nothing on a new install: it sent back every row and refused two of its own, so a location could not be given there. Only what was changed is sent (seen there: the location was saved) | `007782bb` |
| A link to a relay with its own key that failed cleared both boxes and left no word of why once the message had gone | `efd5b625` (the message not yet seen there) |
| Windows with no Python: the safety checks rightly block everything, the guides included, and the agent could only send the person to python.org. The installer fetches Python itself, for them only and its signature checked, and the block's message names it (a clean Windows 11: from no Python to finished in 169 s; the y/n question not yet seen answered) | `993a8fc9` |
| On Windows the plate solver and its 400 MB of stars were left to the person; the agent worked out how to put them in. The installer offers it (tried there: 182 s for the whole of it; not yet tried on a picture) | `install.ps1 -Stars` |
| `./ty onboard` said "no filter wheel" above a list with one plugged in; it says none is in the settings yet | `onboard.py` |
| A chat could name a camera that had no table of its own. It was saved, and then every command stopped, the link to the chat first. Such a setting is refused (seen there) | `03cb90e9` |
| A chat could not describe a camera of another name, its corrector or its driver, so set-up from a browser ended at a file to be edited by hand (seen there: ChatGPT then did all of it) | `ead5d1cc` |
| A wheel named Lum, Green, H-alpha and S2 had no filter the programmes could ask for (seen there) | `25b813f7` |
| A task asked about in its first second was "no such task" (tested here, not yet seen there) | `25b813f7` |
| A slow computer's first look at the rain radar was given as unavailable. It says to ask again (tested here; there the second look answered) | `34b6d7a5` |
| The satellite sign-in was given as a command that no longer runs | `34b6d7a5` |
| A rain watch started with the telescope indoors ended without saying why (tested here, not yet seen there) | `b851eb0f` |
| On Windows the filter wheel answered and never turned: the first byte of each command was taken as a report number (seen there with the trial's own mend, the same change; Linux as before) | `sxwheel.py` |
| On Windows a background job given as `.\ty rain` could not start (seen there) | `6db30399` |
| On Windows the Met Office's hour by hour chance of rain was always "unavailable": its file was deleted while still open (seen there; two cloud files read the same way, tried on Linux only) | `metoffice.py` |
| With only a camera plugged in, `ty snap` refused and nothing said how to take a picture indoors. The camera's set-up says it (tested here, not yet seen there) | `09f5c96a` |
| A frame lost for coming back too soon did not say what keeps them, and a camera adding 1.27 s for each second asked was told "as it should" (tested here, not yet seen there) | `altair.py`, `camera_test.py` |
| A mount set to another place in N.I.N.A. was called ready, and a night would have been started on it; only a GoTo was refused, with a cure that cannot work there. Both refuse now and say what to press (seen there) | `8e319b50` |
| The check's last line then gave the Dec motor's direction as the reason, whatever it was (seen there) | `1ad1fe0d` |
| The refusal for a guard that has not run named a command that does not exist | `nightorder.py` |
| N.I.N.A. without its plugin was said, and not what to press (seen there; the steps are those of that screen) | `9b3f213b` |
| A night started half a minute after the guard went in on Windows was refused, as the guard's first run had not finished. Putting it in waits for that (seen there, 13 s) | `9cd6ab34` |

**Ours, not TelescopeYoke's:** between two turns our own script restarted the owner's INDI server, which the agent noticed and asked about; and our guard stopped a harmless read and, later, a note being written.
