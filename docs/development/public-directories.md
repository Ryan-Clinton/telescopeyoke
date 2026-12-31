# Being listed in Claude's and ChatGPT's directories

[Operate from a chat: the guide](../chat.md) · [A night from a chat](night-from-a-chat.md) · [Privacy, draft](relay-privacy.md) · [Terms, draft](relay-terms.md)

**Status, 31 December 2026: built and running, closed to new telescopes, nothing submitted.** The owner gave the go for a public relay that day.
Opening it to anyone, publishing the privacy and terms pages, and each submission wait for a go of their own.

The aim: someone finds TelescopeYoke inside the AI they already use, pairs their own telescope and asks about it, with no server of their own.
The telescope does its whole night without the relay, and would if the relay went for good.

## How it is made

One shared relay at one address, which both directories take from an individual. (An address for each customer needs Anthropic's Verified label
or an established relationship with OpenAI.) `relay.py` has two doors:

| | `/mcp` | `/read` |
|---|---|---|
| For | a person's own connector | the directories |
| Tools | what the telescope says that chat may have | thirteen that read (`relay.PUBLIC`), said by the relay itself, the same for everyone |
| Refused by | the telescope | the relay, and the telescope again |
| Answers | whole | short, by `publicview.py`: no site name, coordinates, airports' names, folders or commands |
| Instructions to the AI | the project's procedures | none: no `get_procedure`, no `get_agent_context`, descriptions that only describe |

A sign-in at one is no good at the other. A new telescope gets its key with `./ty chatlink join`; at most 40 a day may, one address about one a
minute, and unused ones are swept. A reviewer signs in with a login and password to a **pretend** telescope only: the relay will not make such a
login for a real one, so ordinary pairing is as strict as it was. That telescope runs on the relay's server under its own user, from
`scripts/relay-server/` (`reviewer.service`, `sample.sh`).

## Against the published requirements

Read on 31 December 2026 from the pages at the end. Read them again before submitting: they change.

| Requirement | Whose | Here |
|---|---|---|
| Public HTTPS, Streamable HTTP; OAuth with PKCE S256, discovery, registration, rotated refresh tokens, `iss` | both | met; tried from outside |
| A title and true hints on every tool; narrow descriptions; no instructions to the AI | both | met at `/read` |
| Short answers; errors that say what is wrong | Anthropic | met: 2,600 characters at most on the sample, no program traces |
| A demo account with a login and password and sample data, nothing to configure | OpenAI; Anthropic for Verified | met |
| Privacy policy, terms, support address | both | drafted; **not published**, and the contact address is not settled |
| Proof of the address | OpenAI | ready: `relay.py challenge TOKEN` |
| Five prompts that work, three that should not | OpenAI | written, in `scripts/relay-server/plugin/plugin.json`; **not yet run in a chat** |
| A recorded walkthrough | OpenAI | **not made** |
| Every tool through the MCP Inspector | Anthropic | done, all thirteen, on a relay and a pretend telescope on one computer |
| Every tool through real Claude and ChatGPT chats at `/read` | both | **not done** |
| Who submits: a paid Claude plan; OpenAI's identity check, a project without EU data residency | each | the owner's |

Neither directory's rules mention telescopes, hardware or physical movement, for or against. That is not permission. On a real telescope a chat
reads and cannot act, so the listing says it reads and nothing more. Control goes on in parallel ([the order](night-from-a-chat.md#in-order)); added
to a listing, it would be reviewed again.

## What has been tried

- `tests/test_chatlink.py`: one telescope's chat never reaching another's; two chats at one telescope with different permissions, the telescope
  gone and back; a permission taken back while it is away; tokens of the wrong door, revoked, spent, expired; a new key; deletion leaving nothing;
  registration closed, open and full; malformed requests.
- `scripts/relay-server/check.py`, from outside through Cloudflare, as a reviewer: 25 checks, all passed, every tool in under 4 s. The first run
  found the pretend telescope using the wrong Python and a program's trace sent to the chat; both mended.
- On the author's own records: `check_equipment` gave the site's name, a town. The name is now taken out of every answer.

## Submitting, in order

1. A telescope that is not the author's joins and asks. Not a rule of either directory; the sensible test.
2. Publish the privacy and terms pages. Then `relay.py open`.
3. All thirteen tools and the eight prompts through a real chat of each at `/read`, and the walkthrough recorded from one.
4. **Anthropic:** claude.ai/directory/manage, Submit new, MCP connector: the address, listing words, links, compliance questions. No test
   account in the form: a reviewer asks by email.
5. **OpenAI:** identity check; zip the inside of `scripts/relay-server/plugin/` with the recording's address added as
   `review.demo_recording_url`; platform.openai.com/plugins, Upload plugin; connect the server and prove the address; the reviewer's login goes in
   Review details, never in the zip. Field limits and the category list are to be checked against the form.

After that it is looked after for as long as it is listed: faults answered, security problems mended promptly, both told of material changes.

## Running it

On the server ([the relay's guide](../chat.md#running-a-relay)): `relay.py open` and `close`; `list`; `remove RIG`; `reviewer RIG LOGIN` makes a new
password, the old one ending. After a change to `PUBLIC`, copy `relay.py` over and restart: both directories scan the tools again.

## Sources

Anthropic: [policy](https://support.claude.com/en/articles/13145358-anthropic-software-directory-policy),
[checklist](https://claude.com/docs/connectors/building/review-criteria), [submission](https://claude.com/docs/connectors/building/submission),
[test accounts](https://claude.com/docs/connectors/building/testing).
OpenAI: [guidelines](https://developers.openai.com/apps-sdk/app-submission-guidelines), [submission](https://developers.openai.com/apps-sdk/deploy/submission),
[packaging](https://developers.openai.com/plugins/build/plugins.md), [server review](https://developers.openai.com/plugins/deploy/app-review.md),
[tool hints](https://developers.openai.com/plugins/reference), [sign-in](https://developers.openai.com/apps-sdk/build/auth).
