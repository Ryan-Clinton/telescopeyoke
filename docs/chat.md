# Ask your telescope from an ordinary chat

Ask Claude or ChatGPT, in a browser or on a phone, how tonight looks, whether
it is clouded out, how the guiding went or how many frames were kept. No
terminal, and no coding agent running. On a real telescope it only reads: it cannot
move the telescope, use the camera or change anything.

**On the pretend telescope a chat can do the whole evening**: set it up, focus with
you at the knob, tell you which bolts to turn, image a night's plan, find a fault, change
its mind and park ([below](#work-the-pretend-telescope)). That is how it is being proven
before a real one is ever offered.

**How far it is proven (30 December 2026):** the way in was tried from outside
on the owner's telescope, signing in as a chat does and asking all of the then eleven
tools ([the record](validation.md#30-december-2026-the-telescope-asked-from-outside)).
The same evening an ordinary ChatGPT chat (a Plus account, in a browser) was
connected and asked about the sky and the last guiding: right figures, each with
its age. So was a Claude chat, right too. On 31 December both ran whole nights
on the pretend telescope ([the record](validation.md#31-december-2026-whole-pretend-nights-from-browser-chats)).
Not tried: a real night with the telescope at work.
One relay runs, the owner's; it has no way for someone else to sign up yet.

## Connect a chat

1. On the telescope's computer: `./ty chatlink on https://relay.ryanclinton.uk`.
   It asks for this rig's key, which whoever runs the relay gives you.
2. In the chat, add a custom connector (Claude: Settings, Connectors, Add
   custom connector; ChatGPT: Plugins, Add, Add custom MCP server) with the
   address `https://relay.ryanclinton.uk/mcp` and sign-in by OAuth.
3. A page asks for a one-time code. On the telescope's computer run
   `./ty chatlink code`, type the code there and choose Allow. Only do that on
   a page your own chat has just opened.

Claude allows custom connectors on every plan, one on Free. ChatGPT Plus has
them too (seen on 30 December 2026).

`./ty chatlink status` lists the chats connected, `log` what they have asked,
`revoke` ends them at once, `off` turns it off.

## Work the pretend telescope

No telescope is needed, only the relay and a chat connected as above.

1. Stop the real telescope's link (`systemctl --user stop ty-chatlink`) and run `TY_DEMO=1 ./ty chatlink serve` in its place; start it again afterwards.
2. `./ty chatlink status` gives the chat's ID; `TY_DEMO=1 ./ty chatlink permit ID` lets that one chat act. Then start a new
   chat (Claude) or press Refresh tools on the plugin's page (ChatGPT), as a chat keeps the tools it began with.
3. Tell it the scope is out. It will ask for the night to be armed: `TY_DEMO=1 ./ty nightorder arm --until 06:00`.
4. Ask as you would a person: "set it up", "M81 till you have 60 good frames, then M51, then park", "why are there no
   frames?", "forget that one, do M94", "call it a night".
5. `TY_DEMO=1 ./ty simulator sky --cloud on`, `--unplugged on`, `--focus 3` or `--polar 1.4 0.8` make things go wrong.
   `TY_DEMO=1 ./ty simulator restart` is the handset switched off and on, when it asks you for that.

What it can be asked, and what no chat reaches: `./ty chattools` and `./ty chattools --missing`. Who may do what is in
[the design](development/night-from-a-chat.md#who-may-do-what).

**What a chat cannot do, by its nature:** it answers when spoken to. It will not wake because of cloud or watch a run, so the
night runs, waits and parks by the telescope's own rules, and faults go to your phone.

## What it tells you

Each live reading is **live**, **stale** or **unavailable**, with its age:
satellite, airports, radar, security camera, the telescope's own camera, and
PHD2's guiding. A forecast is called one. With the telescope's computer off or
offline, the chat is told that and nothing more.

Since 31 December 2026 there are 36 reading tools, setup progress, kit and software checks, calibration frames, light
collected and results among them. The newer ones have been asked by chats on the pretend telescope only.

## How it works

```
Claude or ChatGPT ──HTTPS, OAuth──▶ relay.py ◀──HTTPS, dialled out── chatlink.py ──▶ mcp_server.py
                                    (a web server)                    (the telescope's computer)
```

- **Nothing listens at the telescope.** Its computer dials out with its own
  key, so there is no port to open and no account on the server.
- **The code is the sign-in.** It is made at the telescope, works once and for
  ten minutes, and says which telescope. The relay is given only its digest.
- **The relay knows many telescopes** and sends a question to the one its token
  belongs to. It keeps no answers, only each rig's list of tools.
- **Reading only is enforced at the telescope.** `chatlink.READS` names every
  tool let out, so one added to the MCP server later is refused until it is
  named; and in that process `Mount.may_move` refuses whatever calls it.
  On the pretend telescope only, a chat permitted there can also run a night
  ([design](development/night-from-a-chat.md)); on the real one that is refused.
- **Nothing waits for it.** It is a process of its own, last in line for the
  processor. With the internet gone, the night goes on.

What is trusted: whoever runs the relay could read the questions and answers
passing through it. They could not move the telescope.

## Running a relay

`scripts/relay.py` is one file with no dependencies. Its systemd unit and nginx
configuration are in `scripts/relay-server/`. `relay.py --db FILE add NAME`
prints a new rig's key once; `list` and `remove RIG` are the rest.
