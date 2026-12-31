# Ask your telescope from an ordinary chat

Ask Claude or ChatGPT, in a browser or on a phone, how tonight looks, whether
it is clouded out, how the guiding went or how many frames were kept. No
terminal, and no coding agent running. It only reads: it cannot move the
telescope, use the camera or change anything.

**How far it is proven (30 December 2026):** the way in was tried from outside
on the owner's telescope, signing in as a chat does and asking all eleven
tools ([the record](validation.md#30-december-2026-the-telescope-asked-from-outside)).
The same evening an ordinary ChatGPT chat (a Plus account, in a browser) was
connected and asked about the sky and the last guiding: right figures, each with
its age. So was a Claude chat, right too. Not tried yet: a night with the telescope at work.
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

## What it tells you

Each live reading is **live**, **stale** or **unavailable**, with its age:
satellite, airports, radar, security camera, the telescope's own camera, and
PHD2's guiding. A forecast is called one. With the telescope's computer off or
offline, the chat is told that and nothing more.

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
