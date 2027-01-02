# The directories' rules, and how the public connector meets each

[How the connector is made, and what is left](public-directories.md) · [Offering something to another project](offering-upstream.md)

**These hold for every change to the public connector, not only on the day it is submitted**: `relay.PUBLIC`, `publicview.ACTS`, the relay's
`/telescope`, `publicview.py`, the plugin package, the privacy page and the terms. Both companies look again after listing, and a listing can be removed.

Read on 31 December 2026 (Anthropic's policy, checklist and submission page again on 1 January 2027, nothing in this table changed): Anthropic's four pages whole; OpenAI's guidelines, review and security pages whole, the first 40,000 characters of
its submission and sign-in pages, and a summary of the rest of those two (marked *summary*). None shows a date of its own. **The rules as they are
now always win:** they are read again just before submitting, and after any notice of a change.

"Must" is the page's own word or a stated cause of rejection. "Ours" is our own rule, which neither asks for.

## Anthropic

[Policy](https://support.claude.com/en/articles/13145358-anthropic-software-directory-policy) (numbers are its own),
[checklist](https://claude.com/docs/connectors/building/review-criteria), [submission](https://claude.com/docs/connectors/building/submission),
[terms](https://support.claude.com/en/articles/13145338-anthropic-software-directory-terms).

| | Must | Met by | State |
|---|---|---|---|
| 1A, 4 | Within the usage policy; no money moved, no AI-made pictures or sound, no advertising, no adult content | One's own telescope, read and operated. Its pictures are photographs | met |
| 1D, 1E | Personal data handled with care; nothing taken from the conversation beyond what the tool needs | Values only a telescope needs: targets, minutes, filters, a direction, a setting. The three that take free words say what they are for: what equipment the owner says they have, what somebody sees wrong, why the schedule is changed | met |
| 1G | No reading of memory, chat history or files; no profile of the user | No tool asks for any | met |
| 2A, 2B | Each description narrow, says what and when, and matches what the tool does | `relay.PUBLIC`, `publicview.ACTS`; `check.py` calls the thirteen and, with `--act`, an evening of the rest | met |
| 2D, 2E, 2F, 2G | No calling, blocking or instructing; no instructions fetched from elsewhere; none hidden | `test_the_public_descriptions_describe_and_do_not_direct`; no `get_procedure` or `get_agent_context` | met |
| 3A | A privacy policy link: what is collected, why, how long | [Privacy](https://ryanclinton.uk/projects/telescopeyoke/privacy/) | published 1 January 2027 |
| 3B, terms | A support contact, and a way to report a security problem | telescopeyoke@ryanclinton.uk, and the help page's Support section | made and tested; the pages are published |
| 3C | Public documentation: how it works, what for, troubleshooting | [Help](https://ryanclinton.uk/projects/telescopeyoke/connector/) | published 1 January 2027 |
| 3D | A test account with sample data | The reviewer's login and the pretend telescope | met |
| 3E | Three working example prompts | The first three in `plugin.json` | written, **not run in Claude** |
| 3F | Own the address and what is behind it | ryanclinton.uk | met |
| 3G, 3H | Kept up; material changes told to Anthropic | The owner, for as long as it is listed | on listing |
| 5A | Errors that help, never a bare "error" | `publicview.call()` | met |
| 5B | Answers in proportion; a way to leave text out | The thirteen under 3,000 characters on the sample; `detail` is off unless asked for; a task's lines are as many as asked for | met |
| 5C, 5E | Names of 64 characters or fewer; a title and hints on every tool | `test_the_package_keeps_to_the_directories_limits` | met |
| 5D, 5F | OAuth 2.0; Streamable HTTP | `relay.py` | met |
| checklist | Reading and writing never in one tool; every tool answers valid values | A tool either reads or acts, and its hint says which | met; **[some need what the reviewer's telescope has not got](public-directories.md#the-reviewers-telescope)** |
| checklist | Every tool tried in the MCP Inspector **and** as a custom connector in Claude (both, on the checklist; the submission page's own step says either). The form asks for it to be confirmed | The Inspector, [all 106 on one version, 1 January 2027](public-directories.md#what-has-been-tried), at the public address on the pretend telescope (`check.py --inspector`), each task to its end | **the Inspector met; Claude itself not yet** |
| submission | Name 100 characters, one line 200, description 2,000, one to five categories, documentation, privacy, support, icon, a permanent short name | [The form, answered](submission-answers.md) | to be typed in |
| submission | A paid Claude plan; seven acknowledgements | The owner's | the owner's |
| review | A program scans it and, by default, approves it as a Community connector; it is listed once the publisher selects Publish. Some go on to Verified review, where a person tries every tool with a login asked for by email | The reviewer's telescope | nothing to do until then; Publish is the owner's |
| terms | The publisher **indemnifies** Anthropic for claims from the connector; no suggestion of endorsement | | **the owner reads and accepts** |

## OpenAI

[Guidelines](https://developers.openai.com/plugins/plugin-guidelines), [review](https://developers.openai.com/plugins/deploy/app-review),
[submission](https://developers.openai.com/plugins/deploy/submission), [sign-in](https://developers.openai.com/plugins/build/auth),
[security and privacy](https://developers.openai.com/plugins/guides/security-privacy).

| | Must | Met by | State |
|---|---|---|---|
| 1.1, 3.5 | A clear purpose; not an unofficial connector or a mere pass-through | TelescopeYoke's own, by its author | met; said plainly in the listing |
| 1.2 | Complete, not a trial or a demo; works on desktop and phone | | **not yet tried in ChatGPT** |
| 1.3 | A distinct name without "MCP" or "Plugin"; **no price** or promotion, no comparisons | `plugin.json`; the test above | met; it said "free" until 31 December |
| 1.4 | A login and password to a full demo account: no sign-up, no second factor, nothing to set up | The reviewer's login | met |
| 2.1 | A verified person or business, the same name as the listing | | **the owner's** |
| 2.2 | A support contact people can reach | telescopeyoke@ryanclinton.uk | made and tested; the pages are published |
| 3.2 | Fit for ages 13 to 17; not aimed at under 13s | | met |
| 4.1 | A published policy: what data, why, who receives it, how long, what the user controls | [Privacy](https://ryanclinton.uk/projects/telescopeyoke/privacy/), a section for each | published 1 January 2027 |
| 4.2, 6.4 | The least data in; never precise location | No tool takes a place on the Earth. `get_settings` and `change_setting` leave the site out | met |
| 4.4 | The sign-in says what is being allowed | The relay's own page: that it asks to operate the telescope, and that this stays off until permitted there. Two scopes, `telescope.read` and `telescope.control`; a chat that asks only to read is held to it | met |
| 6.1, 6.2 | Clear, distinct names; one tool, one operation; none needs another plugin | `relay.PUBLIC`, `publicview.ACTS`; `test_every_tool_is_there_or_has_its_reason` | met |
| 6.3 | The three hints, each a plain true or false, and true to what the tool does | The test above; reasons in [the table below](#why-each-hint) | met |
| review | Answers hold only what was asked: no internal numbers, logs, or times "unless strictly required" | For the thirteen, `publicview.HOW` names every field sent. The others answer in the telescope's own words, with the place, folders and commands taken out: a task's newest lines are how somebody follows it. Only the telescope's own tasks can be read, not the rest of what its computer runs. Every reading tool was asked on the author's own telescope on 31 December, and the answers held against its passwords, keys, account and computer names, position, serial numbers and addresses: none was there. `check.py` looks for the same kinds in every answer it is given | met for the thirteen; **a reviewer may query the times, and the lines of a task** |
| sign-in | OAuth 2.1, PKCE S256, `resource`, `iss`, a 401 that points to the metadata | `check.py`, `tests/test_chatlink.py` | met |
| sign-in | Each tool says it needs a sign-in (*summary*) | `securitySchemes` in `public_tools()` | met |
| submission | The address proved by a token | `relay.py challenge TOKEN` | ready |
| submission | Exactly five prompts that should work and three that should not, each run first, on every surface | `plugin.json` | written, **not run** |
| submission | A walkthrough film at an open address, that shows "the test cases and plugin functionality" | Made on 2 January 2027: one continuous screen recording of one ChatGPT chat, waits left in: all eight test cases, nothing else. The two public films are edited demonstrations and do not serve | **made, not uploaded** |
| submission | Privacy, terms, support and website addresses that open | [Privacy](https://ryanclinton.uk/projects/telescopeyoke/privacy/), [terms](https://ryanclinton.uk/projects/telescopeyoke/terms/), [support](https://ryanclinton.uk/projects/telescopeyoke/connector/#support), [website](https://ryanclinton.uk/projects/telescopeyoke/) | all four open, 1 January 2027 |
| submission | No password in the package | Checked by the test | met |
| submission | Limits (*summary*): name 30, short description 30, long 4,000, three prompts of 128, square icon of 48 or more | The test above | met |
| review | A project without EU data residency; no hurrying them; press@openai.com before any announcement | | the owner's |
| review | After listing: old values go on working while a change is checked; a new address means everyone signs in again | A change to `PUBLIC` adds, and does not rename | on listing |

### Why each hint
**The thirteen that read:** `readOnlyHint` true and `destructiveHint` false, as each looks something up or works it out, and nothing is changed, started or sent.
`openWorldHint` is true for `get_sky_now`, `get_night_plan` and `list_targets`, which ask public weather and sky services, and false for the ten that
read only the user's own telescope.

**Those for a permitted chat** take theirs from the tool itself (`chattools.listing`, `mcp_server.night_tool_list`), so they cannot differ from what it does:

- `readOnlyHint` is true only for one that looks: a state, a list, a setting. Everything that starts, moves, keeps or measures is false, so that both
  companies' apps ask the person first.
- `destructiveHint` is false only for one that adds something and takes nothing away: a plan made, a frame taken, a fault looked for, a public catalogue asked.
  It is true for the rest, by what each may do at its worst. OpenAI's page says outright that being able to undo a thing is no reason to say false:
  - **every tool that moves the telescope** (`chattools` level `move`, `start_night`, `resume_night`). It keeps to its limits, but what turns is a
    real thing with people and a tripod near it, and where it was pointing, and whatever was being done there, is ended;
  - **what stops or cancels work**: `stop_task`, `stop_mount`, `stop_night`, `park_now`, `pause_night` (ended if nobody resumes it), `change_night`, `change_schedule`,
    `tell_imaging_run`, `warm_camera`;
  - **what replaces something kept**: a setting, home, the clock, a landmark of the same name, the focus, a stack, a finished picture, a measurement, a master frame, an answer; and
    `free_disk_space`, which moves frames to another disk. No tool deletes a raw frame.
- `openWorldHint` is true for those that ask public catalogues and services, and for the evening's setup and the nights that begin with it, which start the rain watch. None posts or
  sends anything. `test_what_ends_moves_or_replaces_something_says_so` holds the first two to this.

## Before every change to it, and before submitting

- [ ] (must) The rows above still hold, or are changed here with the code, with what shows it.
- [ ] (must) `tests/test_chatlink.py` and `tests/test_publicdoor.py` pass, then `check.py` from outside once deployed.
- [ ] (ours) Each tool the change adds or alters, tried from outside in the MCP Inspector (`check.py --rest NAME ... --inspector`, or `--act` for those of an evening).
- [ ] (must) A field newly sent, or newly kept, is on the privacy page first.
- [ ] (ours) A new tool goes into `publicview.ACTS` with a description that only describes, or into `NOT_OFFERED` with its reason; then `./ty chattools --public`.
- [ ] (ours) A tool that acts is for a chat its owner has permitted, and one that moves the telescope or uses its camera needs it armed as well. Neither is ever
      given by the relay or by a chat.
- [ ] (must) Once, before submitting: every tool tried in the MCP Inspector (`--act` and `--rest`) **and** in Claude. One is not a stand-in for the other. Anthropic
      asks this of a submission, not of each change.
- [ ] (ours) Before submitting: the rules read again; every "not yet" above gone; and someone who did not write it holds the whole of it against
      this page and the companies' own.
