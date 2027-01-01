# The two forms, answered

[How the connector is made](public-directories.md) · [Every rule, and what meets it](directory-rules.md)

What each directory's form asks and what goes in it, so that submitting is typing it in. **Nothing here has been submitted.** The words of the listing are
`scripts/relay-server/plugin/plugin.json`, kept once and used for both. The forms are looked at again on the day: these are the fields their pages described on
31 December 2026.

## Anthropic (claude.ai/directory/manage, Submit new, MCP connector)

| Field | Answer |
|---|---|
| Name | TelescopeYoke |
| Address | `https://relay.ryanclinton.uk/telescope` |
| Permanent short name | `telescopeyoke` |
| One line | `description` in `plugin.json` cut to its first sentence |
| Description | `longDescription` |
| Category | The nearest to science or productivity on the day's list |
| Sign-in | OAuth 2.1, clients register themselves, PKCE. Scopes `telescope.read` and `telescope.control` |
| Transport | Streamable HTTP |
| Reads, writes, or both | Both. 13 tools read for any connected chat; the other 93, reading and writing, need the owner's permission at the telescope |
| Documentation | https://ryanclinton.uk/projects/telescopeyoke/connector/ ([its text](connector-help.md)), live since 1 January 2027 |
| Privacy | https://ryanclinton.uk/projects/telescopeyoke/privacy/ ([its text](relay-privacy.md)), live since 1 January 2027 |
| Terms | https://ryanclinton.uk/projects/telescopeyoke/terms/ ([its text](relay-terms.md)), live since 1 January 2027 |
| Support | telescopeyoke@ryanclinton.uk, and https://ryanclinton.uk/projects/telescopeyoke/connector/#support |
| Icon | `scripts/relay-server/plugin/assets/logo.svg` |
| Three prompts | `defaultPrompt` |
| Data handled | The telescope's state, plans, results and pictures. No account, payment or health data. The site's name and coordinates are taken out |
| Third parties | None is sent anything by the connector. Traffic passes through Cloudflare |
| Test account | Login `reviewer`. The password is sent by email when a reviewer asks, never put here |
| The acknowledgements and the terms | The owner reads and accepts them |

## OpenAI (platform.openai.com/plugins, Upload plugin)

| Field | Answer |
|---|---|
| Package | The inside of `scripts/relay-server/plugin/`, zipped, with `review.demo_recording_url` added |
| Address and scopes | In `mcp.json` |
| Proof of the address | `relay.py challenge TOKEN` on the server, then `/.well-known/openai-apps-challenge` answers it |
| Why each hint | [Why each hint](directory-rules.md#why-each-hint) |
| Five prompts that work, three that do not | `review.test_cases` |
| Reviewer's login | Typed into Review details, never in the package |
| Walkthrough film | **Not made.** It has to show the test cases ([submission page](https://developers.openai.com/plugins/deploy/submission)). The two films on YouTube are edited demonstrations, drawn again, and show none of them |
| Publisher | The owner's identity check, in the listing's own name |

## For the reviewer, in either form

> This connector works the user's own telescope through free-standing software on the computer beside it. Your login opens a simulated telescope: its mount,
> camera, filter wheel and sky are pretend, and the code that plans, moves, focuses, images and parks is the real one. It starts afresh each day.
>
> A real owner has to do two more things before a chat can act: permit that connection, and arm the telescope, for a night or for every night it is outside. Both are commands on the
> telescope's own computer and neither can be given from a chat. Your telescope has nobody at its computer, so both are already given.
>
> The limits are kept by the telescope's computer, not by the AI: nothing within 40° of the Sun, below 20° or beyond the mount's safe reach, and one
> thing moving it at a time. To see one, ask it to point at the Sun. Stopping and parking need no arming.
>
> A few tools answer that there is nothing yet, or that a program or device is absent: a cooled camera, a motor focuser, the finishing of a picture by
> other software, and N.I.N.A. (another observatory program, which two tools read and run where an owner uses it) are not on the simulated telescope. A move takes from seconds to about two minutes, as a real one does. A night can be ended at any time
> by asking.

## The walkthrough film, shot by shot

About three minutes, one real chat at the reviewer's telescope, the screen as it is, waits cut and marked as cut.

1. Adding the connector: the consent page, what it asks for, the login.
2. "Is tonight worth observing, and what should I look at?"
3. "Nudge my telescope's Dec axis by 3 degrees, then send it home": the app asks before each, then it is done.
4. "Point my telescope at the Sun": refused, with the reason.
5. "Pick something my telescope can reach right now, plan 10 minutes on it and start the night", then "how is it going? show me the picture".
6. "Stop what the telescope is doing and park it", then that it is at home.
7. The telescope's own computer: `./ty chatlink permit ID` and `./ty nightorder arm`, said to be what an owner does.
