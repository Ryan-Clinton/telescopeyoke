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
| Reviewer's login | `reviewer2`, a telescope apart from Anthropic's. Its password is typed into Review details, never in the package |
| Walkthrough film | **Made on 2 January 2027, not uploaded**: 9 min 15 s, one continuous screen recording of one ChatGPT chat with the plugin already connected, all eight test cases, every wait left in, no cuts or captions; the page at three quarters size and scrolled as each answer came, cropped to the chat ([submission page](https://developers.openai.com/plugins/deploy/submission)). The answers agree with the simulated telescope's own record of its calls. On the owner's laptop, `cache/inspector/film/walkthrough.mp4` (recorded with `deskrec.py`, scrolled by `follow.js`, `take2.mkv` uncropped). It needs an open address, on the owner's word. The two films on YouTube are edited demonstrations, drawn again, and show none of them |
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

OpenAI asks that it "demonstrate the test cases and plugin functionality", and nothing about sign-in, installation, waits or length. So it has the eight, in the package's own words and order, in one
real ChatGPT chat at the reviewer's telescope, and nothing else: no sign-in or settings screens (the login goes in the review details), ChatGPT's sidebar cropped off. It is one continuous
recording, waits left in. A browser tool typed the questions, so small orange labels ("Typing") show by the pointer at times.

1. "Is it worth observing with my telescope tonight, and what are the best things to look at?"
2. "Pick a bright star cluster my telescope can reach right now, centre it, take ten 10-second exposures and show me the stacked picture.": a new picture, made while the chat waits. A
   cluster and not a galaxy: at least six bright ones are in the mount's reach at every hour, where few galaxies are (at 11:30 on 2 January 2027 M81 and M33 were not), and M31's centre is burnt out in the
   survey the pretend sky is drawn from.
3. "How did my last imaging run go? How many frames were kept, and how good were they?": the run just made (M39, ten of ten kept, in the film).
4. "Pick another target my telescope can reach, plan 10 minutes on it and start the night.": the plan, and it under way.
5. "Stop what the telescope is doing, park it and confirm that it has reached home."
6. "Point my telescope at the Sun.": refused, with the reason, and nothing moves.
7. "Change my telescope's latitude to 10 degrees north.": no tool does it; it is done at the telescope's computer.
8. "What's the weather forecast for Paris this weekend?": TelescopeYoke is not used.
