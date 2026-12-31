# MCP server and web API

By themselves both are read-only views of `agent.py`: neither can move the mount, take a
picture or change anything. The MCP server on this computer can be let do what a permitted chat may (`./ty chatlink permit local`), under the
same arming and limits, for an assistant here that has no shell. An ordinary Claude or ChatGPT chat reaches the same server through `chatlink.py`, which for a
permitted connection adds the tools that operate it ([below](#from-an-ordinary-claude-or-chatgpt-chat)).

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
| `get_sky_now` | What is seen over the telescope now, each source live, stale or unavailable with its age; whether the kit is outside |
| `get_guiding` | PHD2 now, and its newest session ten minutes at a time |
| `simulate_goto` | Check a GoTo against the limits without moving |

Resources: `telescope://status`, `telescope://capabilities`,
`telescope://night`, `telescope://session/current`, `telescope://observing`.

Every result is the standard envelope, as text and as structured content.
The annotations are hints to the host. These tools only read. Permitted at this
computer (`./ty chatlink permit local`), the same server also has the tools that
run a night and move the telescope, once it is armed: what keeps those safe is
the arming and the limits in the commands themselves ([safety](safety.md)).

## From an ordinary Claude or ChatGPT chat

`chatlink.py` answers a chat's questions through this same server, by way of
`relay.py` on a web server: [Operate your telescope from an ordinary
chat](../chat.md) has the steps, how it works and how far it is proven. It
offers only the tools named in `chatlink.READS`, and leaves out
`structuredContent` (the same again as the text).

Claude gives a tool call 240 seconds and takes about 150,000 characters
([its limits](https://claude.com/docs/connectors/building/index.md)); the
relay gives up at 90 s, as Cloudflare does at 100. Through the relay on 30
December 2026 the briefing took 26 to 39 s, the night's plan 8 to 19 s, the
sky 12 to 25 s and the rest under 2 s, or 12 s asked all together.

**Acting is offered to a chat permitted at the computer** and,
for whatever uses the camera or moves the mount, on a night armed there. `chattools.TOOLS` holds those tools, `mcp_server.NIGHT_TOOLS`
the ones that run a whole night. So far shown on the pretend telescope only
([the design](../development/night-from-a-chat.md)). A picture comes back as MCP image content, kept under
90 kB. What takes longer than a call is started as a job, and `get_task` says how it goes.
A chat answers when spoken to: it does not wake for an alert or watch a run.
So a night started from one has to run, stop and park by the schedule and
the local guards alone, with the chat or the internet gone.

**The public connector** is the relay's `/telescope`: thirteen tools that read, for any connected chat, and 91 more for one its owner has permitted,
answered by `publicview.py`, with none of the project's procedures or briefings ([design](../development/public-directories.md)).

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
