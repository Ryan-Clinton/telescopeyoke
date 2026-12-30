# MCP server and web API

Both are read-only views of `agent.py`. Neither can move the mount, take a
picture or change anything.

## MCP

```bash
claude mcp add telescopeyoke -- /path/to/telescopeyoke/ty mcp_server
```

It speaks MCP over stdin/stdout with no extra library. Tools, all marked
read-only and idempotent:

| Tool | Use |
|---|---|
| `get_agent_context` | Start here: a short briefing |
| `get_capabilities` | What is available; motion limits |
| `get_status` | Mount, camera, imaging, solver states |
| `get_night_plan` | Verdict, clear window, Moon, discovery fields, best now; without the papers `./ty night` lists |
| `list_targets` | Ranked targets (`limit`, `kind`, `now_only`) |
| `get_target` | One object: position now, whether a GoTo is allowed |
| `get_current_session` | The imaging run; frames only if asked |
| `get_observing_state` | Sky (the forecast's), last focus, tracking and the run in one snapshot; its notes say when a reading is another night's |
| `simulate_goto` | Check a GoTo against the limits without moving |

Resources: `telescope://status`, `telescope://capabilities`,
`telescope://night`, `telescope://session/current`, `telescope://observing`.

Every result is the standard envelope, as text and as structured content.
The annotations are hints to the host; the real safety is that no motion
tool exists.

## From an ordinary Claude or ChatGPT chat (planned, not built)

The aim: someone with no coding agent asks about their telescope from a
browser or phone. The server above runs on the telescope's computer and
speaks only to a program there, and a chat's requests come from the
provider's own servers, so three things are missing.

1. **HTTP.** The same `handle()` behind MCP's streamable HTTP, listening on
   `127.0.0.1` only. `agent.py` stays the one implementation.
2. **A way in.** Claude's connectors need an address on the public internet,
   port 443 ([Claude's page](https://claude.com/docs/connectors/custom/add-unlisted));
   its private tunnels are for Enterprise plans. OpenAI's
   [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
   dials out from the computer instead. On the owner's rig the way in could be
   the live page's: an SSH tunnel dialled out from the laptop, whose key
   reaches one port on the web server ([Live page](../live-page.md)). Someone
   else has no such server: what they would use is not settled, and it
   decides whether this can be offered to everyone.
3. **Sign-in.** OAuth with PKCE, only the provider's callback addresses
   accepted, the owner's own sign-in before Allow, and access that can be
   revoked. No tool answers without it, reading included: the answers hold
   the site and say when the telescope is out.

It starts read-only. What the tools cannot answer yet:

- **How is the guiding?** Nothing here reads PHD2. `tracking` is the drift
  between frames and the last polar error.
- **Is it clouded out now?** `sky` is the forecast. The satellite, the radar
  and the camera's own looks (`./ty clouds`, `rain`, `skywatch`) are not in it.
- The briefing names shell commands, which a chat cannot run.

Claude gives a tool call 240 seconds and takes about 150,000 characters
([its limits](https://claude.com/docs/connectors/building/index.md)). The night's plan took 28 to 44 s on
the owner's laptop on 30 December 2026, and 7 to 19 s once the calibration
check stopped reading the same masters again.

**Acting (start the schedule, focus, cool, park) comes after, by the design
in [Safety](safety.md#planned-approval-that-an-agent-cannot-grant-itself).**
A chat answers when spoken to: it does not wake for an alert or watch a run.
So a night started from one has to run, stop and park by the schedule and
the local guards alone, with the chat or the internet gone. A stop and a
park must never wait for the arming that a start needs.

## Web API

Served by `serve.py` beside the status page, GET only:

```
/api/v1/status   /api/v1/capabilities   /api/v1/night   /api/v1/context
/api/v1/targets?limit=10&kind=galaxy&now=1
/api/v1/target/M27
/api/v1/session/current?frames=1&limit=50
```

It is on the home network without a login, which is acceptable only because
it is read-only.
