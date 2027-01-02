# Operate your telescope from an ordinary Claude or ChatGPT chat

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Validation](validation.md)

Say what you want, in your own words, to Claude or ChatGPT in a browser. TelescopeYoke gets the telescope ready,
plans the night, takes the pictures, waits for cloud, changes the plan when you change your mind, and parks. No terminal
to type in all night and no coding agent.

**The chat directs; the observatory does the work.** A night, once started, is a schedule on the telescope's own computer.
Close the chat, or lose the internet, and it carries on and parks.

> **Where it stands, 1 January 2027.** Real Claude and ChatGPT chats have run whole nights this way on a **simulated**
> telescope. On a **real** one the same chat can ask, and can act once you permit it and arm the telescope at its own computer: ChatGPT has set one
> up indoors and turned its filter wheel. On 1 January 2027 two chats worked the real telescope step by step for an hour; **a plan left to run with the chat closed has not yet finished on it.**
> [Capability by capability](#what-has-been-shown).

| [![ChatGPT runs a full astrophotography night](films/thumbnail-chatgpt.jpg)](https://youtu.be/MKL0fb5AXSA) | [![Claude hunts a star hidden in a galaxy](films/thumbnail-claude.jpg)](https://youtu.be/dzYduzrytjI) |
|---|---|
| ▶ [ChatGPT runs a full astrophotography night](https://youtu.be/MKL0fb5AXSA) | ▶ [Could Claude find a star hidden in a galaxy?](https://youtu.be/dzYduzrytjI) |

*Edited demonstrations, on the telescope simulator. The pictures below are from them.*

## What to ask

As you would a person. These were all typed into real chats on 31 December:

| You want | Said to the chat | What came of it |
|---|---|---|
| To get started | "I'm new to this. pretend this is my telescope and help me get it set up" | the kit named, what is done and what is next, a first target |
| The evening's setup | "get it set up. I'm standing at the mount so tell me which bolts to turn" | focus first, then the polar bolts one turn at a time, from 1.1° off to 0.1° ([picture](conversations/chat/chat-turns-the-bolts.png)) |
| A night | "I want M81 at gain 800 till you have 60 good frames, 10 mins at most, then follow the star AE UMa for 6 mins, then M51 for 6 mins, then park" | planned, started, and "you can close this chat" |
| Cloud ridden out | "there's cloud about so sit and wait for gaps, don't give up on it" | 26 frames turned down, 42 kept, parked |
| A change | "change of plan, forget AE UMa. do M51 next with 5 mins on it, then M94 5 mins, then park" | the rest of the night swapped, the target running left alone |
| A fault found | "why do we not have any frames 8 mins later?" | the camera, not cloud or pointing; taken up again once the lead was back ([picture](conversations/chat/chat-finds-the-fault.png)) |
| A pause | "pause it a sec, I want to know the focus is still good" | paused, checked, taken up for the 144 frames still owed ([picture](conversations/chat/chat-changes-its-plan.png)) |
| To stop | "right I'm too cold, call it a night" | parked, the night closed, and what was got and not got |

**What an answer looks like.** Asked how the sky was over the real telescope, which bolts to turn, and whether the night was done:

| Now | At the mount | In the morning |
|---|---|---|
| [![Rain over the telescope: satellite, rain radar and three airports, each with its age](films/pictures/sky.jpg)](films/pictures/sky.jpg) | [![Which polar bolt to loosen and which to tighten, and by how much](films/pictures/bolts.jpg)](films/pictures/bolts.jpg) | [![Night complete: both galaxies done, the telescope parked at 23:18](films/pictures/night.jpg)](films/pictures/night.jpg) |

`./ty chattools` lists every tool; `./ty chattools --missing` lists what no chat reaches, and why.

## What has been shown

*By a chat, simulated* is a real browser chat on the simulated telescope. *Without a chat, real* is the same work on the
author's own telescope, by a coding agent or typed commands: the evidence that the thing underneath works. *By a chat, real* is
a browser chat working that telescope under the stars, on one night, 1 January 2027, or indoors where it says so; a dash is not yet tried. The dates and figures are in
Validation: [simulated](validation.md#31-december-2026-whole-pretend-nights-from-browser-chats),
[real](validation.md#1-january-2027-the-real-telescope-worked-from-browser-chats).

| Capability | By a chat, simulated | Without a chat, real | By a chat, real |
|---|---|---|---|
| Finding out what you have; helping a beginner | ✅ ChatGPT | in use | ✅ ChatGPT, indoors |
| The evening's setup, in order | ✅ both | each step; as one command, not yet | its parts; as one command, not yet |
| Focus: checked, and by hand with spoken readings | ✅ both | measuring yes; the spoken aid on made-up stars only | ✅ ChatGPT, checked |
| Focus by motor | ✅ Claude, Ekos on INDI's simulators | ✅ Ekos | ✅ partly, ChatGPT: better, still soft |
| Polar alignment, bolt by bolt; true home | ✅ both | ✅ | ✅ measured, ChatGPT, no bolt turned; home set, Claude |
| Darks; gain for a target | ✅ ChatGPT | ✅ | — |
| Camera cooling | not yet: no simulated cooled camera | ✅ | — |
| A night of several targets, to a number of good frames | ✅ both | ✅ | ❌ failed at its first aim |
| Changing the plan part way | ✅ both | ✅ | the target changed, Claude; a plan, — |
| Cloud: frames judged, gaps waited for | ✅ both | ✅ partly | — |
| A fault found, and the night taken up again | ✅ ChatGPT (camera unplugged) | ✅ partly | — |
| Pause and resume | ✅ both | demo only | resumed, and both tries then refused |
| Stop and park, on request | ✅ Claude | ✅ | a move stopped, ChatGPT; parking, — |
| Parked by itself at the end | ✅ both | ✅ | — |
| Guiding | ✅ Claude, PHD2's own simulator | ✅ partly, PHD2 | ✅ both |
| Filters | ✅ Claude: one change, no filtered run | ✅ | ✅ ChatGPT, the wheel turned indoors |
| Quick pictures and stacks shown in the chat | ✅ both | ✅ | ✅ both |
| A finished picture, by Siril | ✅ both | ✅ | — |
| Transits, papers, results | ✅ both, in part: transits listed, none measured | ✅ partly | — |
| A new star hidden in a galaxy: found, measured, doubted, checked again | ✅ Claude | the search in use; no new star of ours yet | — |
| A nova patrol; following a star; measuring one | ✅ ChatGPT | ✅ partly | — |
| The Moon; the skyline; mirrors; slack in Dec; pointing | ✅ one chat each | varies | — |

There are 119 tools. Of the 117 there were on 31 December, all were asked for in a real chat: 114 answered, and 3 were refused for a good reason ([which](validation.md#31-december-2026-whole-pretend-nights-from-browser-chats)).

**On a real telescope so far.** On 1 January 2027 the author worked the whole telescope under the stars from a ChatGPT and a Claude chat: targets centred, a move
stopped, guided pictures taken and shown, focus, polar alignment measured and true home set. A plan left to run with the chat closed stopped at its first aim, so
**do not count on that yet** ([the record](validation.md#1-january-2027-the-real-telescope-worked-from-browser-chats)). Before that, on 31 December, ChatGPT set the author's kit up indoors on a test computer, from what Ekos there
already held: telescope, mono camera, corrector, filters. It turned the real filter wheel through its seven positions, and was refused once its permission
was taken back ([the record](validation.md#31-december-2026-a-real-telescope-set-up-from-a-browser-chat)). No mount was connected and the main camera stayed shut.
Otherwise chats have asked: the sky, the guiding, tonight's plan, the imaging run, the kit, calibration frames and results. A ChatGPT and a Claude chat each asked the author's telescope about
its sky and its last guiding on 30 December, and gave the right figures with their ages
([the record](validation.md#30-december-2026-the-telescope-asked-from-outside)).

### Where it is going

Next: a plan that finishes with the chat closed; then a whole real night. [A public connector](development/public-directories.md) with the same tools, for Claude's and ChatGPT's directories, is built and not yet open.

## Can I use it now?

| You want to | Today |
|---|---|
| Ask the author's relay to carry your telescope's chat | not open yet. It is built: `./ty chatlink join` will be all it takes |
| Use your own relay | possible: [one file and a web server](#running-a-relay). Only the author's has been run |
| Have an AI run a real night | yes, by a [coding agent](../README.md#with-an-ai-agent) on the laptop: most of the author's nights |
| Try the demo with no chat at all | yes: [Quick start](../README.md#quick-start) |

It is on the `main` branch, not in release 0.5.0.

## Connect a chat

On the telescope's computer, open the application and go to the Welcome screen, "Work it from Claude or ChatGPT". It has a button for each step:

1. **Link** this telescope to the relay. It asks for the key that whoever runs the relay gives you.
2. **In the chat,** add a custom connector (Claude: Settings, Connectors, Add custom connector; ChatGPT: Plugins, Add, Add custom MCP
   server) with the address `https://YOUR-RELAY/mcp` and sign-in by OAuth. A page asks for a one-time code: the Welcome screen
   gives it. Type it there and choose Allow, only on a page your own chat has just opened.
3. **Let that chat act,** once ([what that means](#permission-and-arming)).
4. **Arm the telescope:** for one night, or once for every night it is outside. After that you need not come back to this computer for it.

The buttons are tried on Ubuntu. On Windows the link comes back by itself after a restart, "Let it work the telescope" is tried, and a ChatGPT chat has read the
set-up and put in settings through it (2 January 2027); its code and arming buttons are not tried there; the guard that sees a
telescope home is there too (`.\ty schedule guard --install`), not yet run on Windows.

By command, for a computer with no screen: `./ty chatlink on https://YOUR-RELAY`, `./ty chatlink code`, then the two under
[Permission and arming](#permission-and-arming).

Claude allows custom connectors on every plan, one on Free. ChatGPT Plus has them too (seen on 30 December 2026). Both were
tried in a browser; neither on a phone.

`./ty chatlink status` lists the chats connected, `log` what they have asked, `revoke` ends them at once, `off` turns it off.

## Permission and arming

Connecting lets a chat ask. Two more things, done at the telescope's computer and never by the chat, let it act:

1. **Permit that connection, once:** `./ty chatlink permit ID` (`./ty chatlink status` lists them; `forbid ID` takes it back). It covers every
   conversation held through it, not one.
2. **Arm the night:** `./ty nightorder arm --until 06:00`. Without it a plan can be prepared and not started. It ends at that hour (07:00 if none is given, or 16 hours on when armed by day), when the
   night ends, when the telescope is brought in, or when you turn it off. **Or once for every night:** `./ty nightorder arm --standing` holds
   whenever the telescope is recorded outside, by you or by a chat you have permitted (your phone is told), through a restart too, until `disarm`; a night that
   loses what runs it then goes on by itself, if the mount has kept its power. For a first trial indoors, `./ty nightorder arm --trial`: one hour,
   single moves only, no night.

Within that, a chat needs no approval for each step. It cannot pass a limit: height, the Sun, the meridian, one command
moving the mount at a time and the camera's slow cooling are the code's, whoever asks. Stopping and parking need no arming.
It cannot change your site, the mount's link or speed, or the programs used. Pointed somewhere and forgotten, the telescope is sent home after two hours (or as long as you ask for, up to 12),
and stopped at its limits whoever pointed it, by its own computer: [if that computer dies](development/night-from-a-chat.md#if-the-telescopes-own-computer-dies), nothing on it can.
Who may do what: [the design](development/night-from-a-chat.md#who-may-do-what).

**A chat answers when spoken to.** It does not wake because of cloud or watch a run. So the night waits, stops and parks by
the telescope's own rules, and a fault goes to your phone.

## Work the pretend telescope

No telescope is needed, only a relay and a chat connected as above.

1. Stop the real telescope's link (`systemctl --user stop ty-chatlink`) and run `TY_DEMO=1 ./ty chatlink serve` in its place; start it again afterwards.
2. `./ty chatlink status` gives the chat's ID; `TY_DEMO=1 ./ty chatlink permit ID` lets that one chat act. Then start a new
   chat (Claude) or press Refresh tools on the plugin's page (ChatGPT), as a chat keeps the tools it began with.
3. Tell it the scope is out. It will ask for the night to be armed: `TY_DEMO=1 ./ty nightorder arm --until 06:00`.
4. Ask as above.
5. `TY_DEMO=1 ./ty simulator sky --cloud on`, `--unplugged on`, `--focus 3` or `--polar 1.4 0.8` make things go wrong;
   `--replay M31 FOLDER` plays back the kept frames of a real night instead of simulated ones.
   `TY_DEMO=1 ./ty simulator restart` is the handset switched off and on, when it asks you for that.

## What it tells you

Each live reading is **live**, **stale** or **unavailable**, with its age:
satellite, airports, radar, security camera, the telescope's own camera, and
PHD2's guiding. A forecast is called one. With the telescope's computer off or
offline, the chat is told that and nothing more.

## How it works

```
Claude or ChatGPT ──HTTPS, OAuth──▶ relay.py ◀──HTTPS, dialled out── chatlink.py ──▶ the telescope's own commands
                                    (a web server)                    (the telescope's computer)
```

- **Nothing listens at the telescope.** Its computer dials out with its own
  key, so there is no port to open and no account on the server.
- **The code is the sign-in.** It is made at the telescope, works once and for
  ten minutes, and says which telescope. The relay is given only its digest.
- **The relay knows many telescopes** and sends a question to the one its token
  belongs to. It keeps no answers, only each chat's list of tools.
- **What a chat may do is decided at the telescope**, not at the relay. Until you permit a chat, only the tools named in
  `chatlink.READS` and the reading ones in `chattools.py` are let out. In that process `Mount.may_move` refuses whatever
  calls it: a move is a command of its own, with its own checks.
- **No tool takes a command.** The chat gives targets and amounts; the telescope's computer makes the commands.
- **Nothing waits for it.** It is a process of its own, last in line for the
  processor. With the internet gone, the night goes on.

What is trusted: whoever runs the relay could read the questions and answers
passing through it. They could also ask as a chat you have permitted, while the telescope is armed: within its limits, and it can
always be stopped at the telescope.

## Running a relay

`scripts/relay.py` is one file with no dependencies. Its systemd unit and nginx
configuration are in `scripts/relay-server/`. `relay.py --db FILE add NAME`
prints a new rig's key once; `list` and `remove RIG` do what they say. `open` lets any telescope get its own key (`close` ends that).
