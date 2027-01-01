# The two forms, answered

[How the connector is made](public-directories.md) · [Every rule, and what meets it](directory-rules.md)

What each directory's form asks and what goes in it, so that submitting is typing it in. **Nothing here has been submitted.** The words of the listing are
`scripts/relay-server/plugin/plugin.json`, kept once and used for both. The forms are looked at again on the day: these are the fields their pages described on
31 December 2026; Anthropic's were read again on 1 January 2027.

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
| Data handled | The telescope's state, plans, results and pictures. No account, payment or health data. The site's name and coordinates are taken out; the region, and from a permitted chat's answers the position, could still be worked out, as the privacy page says |
| Third parties | As the [privacy page](relay-privacy.md#who-else-receives-it) has it: the company whose chat asked receives the answer; Cloudflare carries the traffic; IONOS rents out the servers, in the UK; Google receives only an email somebody writes to the support address. Nobody else is sent anything by the service. Weather and sky services are asked by the telescope's own computer, not through it |
| Test account | Login `reviewer`. The password is sent by email when a reviewer asks (they do for a listing that goes to Verified review), never put here or in the form |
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

> TelescopeYoke lets people work their own telescopes by conversation. Each owner installs it on the computer beside their telescope, connects their own equipment, and
> permits their own chat; the service between carries each chat to its own telescope and to no other. Your login opens a separate, simulated one, so that all of it can be
> tried without any equipment: its mount, camera, filter wheel and sky are pretend, and the code that plans, moves, focuses, images and parks is the real one. It starts afresh each day.
>
> A real owner has to do two more things before a chat can act: permit that connection, and arm the telescope, for a night or for every night it is outside. Both are commands on the
> telescope's own computer and neither can be given from a chat. Your telescope has nobody at its computer, so both are already given.
>
> The limits are kept by the telescope's computer, not by the AI: nothing within 40° of the Sun, below 20° or beyond the mount's safe reach, and one
> thing moving it at a time. To see one, ask it to point at the Sun. Stopping and parking need no arming.
>
> A few tools answer that there is nothing yet, or that a program or device is absent: a cooled camera and N.I.N.A. (another observatory program, which two tools read and run where an owner uses it)
> are not on the simulated telescope. Finishing a picture takes about five minutes. A move takes from seconds to about two minutes, as a real one does. A night can be ended at any time
> by asking.

## The walkthrough film, shot by shot

OpenAI asks that it "demonstrate the test cases and plugin functionality". So it has all eight, in the package's own words and order, in one real ChatGPT chat at the
reviewer's telescope: the screen as it is, waits cut and marked as cut. About four minutes.

1. Adding the connector: the consent page, what it asks for, the reviewer's login (the password not shown).
2. "Is it worth observing with my telescope tonight, and what are the best things to look at?"
3. "How did my last imaging run go? Show me the picture."
4. "Nudge my telescope's Dec axis by 3 degrees, then send it home.": the app asks before each, then it is done.
5. "Pick something my telescope can reach right now, plan 10 minutes on it and start the night.": the plan, the yes, and it under way.
6. "Stop what the telescope is doing and park it.", and two minutes later that it is at home.
7. "Point my telescope at the Sun.": refused, with the reason, and nothing moves.
8. "Change my telescope's latitude to 10 degrees north.": no tool does it; it is done at the telescope's computer.
9. "What's the weather forecast for Paris this weekend?": TelescopeYoke is not used.
10. What an owner does at their own telescope's computer, which the reviewer's telescope has done already: `./ty chatlink permit ID` and `./ty nightorder arm`.

## Asking either company something first

Neither asks for it. What their pages already answer (Anthropic's read on 1 January 2027, OpenAI's the same day):

| Question | Anthropic | OpenAI |
|---|---|---|
| Is a simulated telescope enough for the review? | "A standard testing account with sample data" (policy 3D). Nothing on equipment | "A fully featured demo account that includes sample data" (1.4). Nothing on equipment |
| May registration stay closed meanwhile? | Not stated. A submission is scanned and, by default, approved by program; **it is listed only when the publisher then selects Publish** | Not stated. The address must be public and the demo login must work; a plugin is to be submitted only if it is meant for the public |
| How are tools that act marked? | A title, and `readOnlyHint` or `destructiveHint` | All three hints, each true or false |
| Extra rules for equipment that moves? | Nothing stated | Nothing stated |

So only the last is worth asking. OpenAI's page sends questions "before, during, or after submission" to its support. Anthropic's gives mcp-review@anthropic.com, for
escalations. Writing to either is the owner's to decide.
