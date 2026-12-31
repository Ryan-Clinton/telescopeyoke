# The directories' rules, and how the public connector meets each

[How the connector is made, and what is left](public-directories.md) · [Offering something to another project](offering-upstream.md)

**These hold for every change to the public connector, not only on the day it is submitted**: `relay.PUBLIC`, the relay's `/read`,
`publicview.py`, the plugin package, the privacy page and the terms. Both companies look again after listing, and a listing can be removed.

Read on 31 December 2026: Anthropic's four pages whole; OpenAI's guidelines, review and security pages whole, the first 40,000 characters of
its submission and sign-in pages, and a summary of the rest of those two (marked *summary*). None shows a date of its own. **The rules as they are
now always win:** they are read again just before submitting, and after any notice of a change.

"Must" is the page's own word or a stated cause of rejection. "Ours" is our own rule, which neither asks for.

## Anthropic

[Policy](https://support.claude.com/en/articles/13145358-anthropic-software-directory-policy) (numbers are its own),
[checklist](https://claude.com/docs/connectors/building/review-criteria), [submission](https://claude.com/docs/connectors/building/submission),
[terms](https://support.claude.com/en/articles/13145338-anthropic-software-directory-terms).

| | Must | Met by | State |
|---|---|---|---|
| 1A, 4 | Within the usage policy; no money moved, no AI-made pictures or sound, no advertising, no adult content | Readings of one's own telescope. Its pictures are photographs | met |
| 1D, 1E | Personal data handled with care; nothing taken from the conversation beyond what the tool needs | Six values in all (`relay.PUBLIC`): a target, a night, which picture, how many, what kind, more detail | met |
| 1G | No reading of memory, chat history or files; no profile of the user | No tool asks for any | met |
| 2A, 2B | Each description narrow, says what and when, and matches what the tool does | `relay.PUBLIC`; `check.py` calls each | met; `detail` promised twelve targets and gave five until 31 December |
| 2D, 2E, 2F, 2G | No calling, blocking or instructing; no instructions fetched from elsewhere; none hidden | `test_the_public_descriptions_describe_and_do_not_direct`; no `get_procedure` or `get_agent_context` | met |
| 3A | A privacy policy link: what is collected, why, how long | [Draft](relay-privacy.md) | **not published** |
| 3B, terms | A support contact, and a way to report a security problem | | **contact not settled** |
| 3C | Public documentation: how it works, what for, troubleshooting | [chat.md](../chat.md); a page on ryanclinton.uk | **page not written** |
| 3D | A test account with sample data | The reviewer's login and the pretend telescope | met |
| 3E | Three working example prompts | The first three in `plugin.json` | written, **not run in Claude** |
| 3F | Own the address and what is behind it | ryanclinton.uk | met |
| 3G, 3H | Kept up; material changes told to Anthropic | The owner, for as long as it is listed | on listing |
| 5A | Errors that help, never a bare "error" | `publicview.call()` | met |
| 5B | Answers in proportion; a way to leave text out | Under 3,000 characters on the sample; `detail` is off unless asked for | met |
| 5C, 5E | Names of 64 characters or fewer; a title and hints on every tool | `test_the_package_keeps_to_the_directories_limits` | met |
| 5D, 5F | OAuth 2.0; Streamable HTTP | `relay.py` | met |
| checklist | Reading and writing never in one tool; every tool answers valid values | All thirteen read | met |
| checklist | Every tool tried in the MCP Inspector **or** as a custom connector in Claude | The Inspector, all thirteen, 31 December, after that day's last change to them | met; **Claude itself not yet** |
| submission | Name 100 characters, one line 200, description 2,000, one to five categories, documentation, privacy, support, icon, a permanent short name | `plugin.json` has the words | to be typed in |
| submission | A paid Claude plan; seven acknowledgements | The owner's | the owner's |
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
| 2.2 | A support contact people can reach | | **contact not settled** |
| 3.2 | Fit for ages 13 to 17; not aimed at under 13s | | met |
| 4.1 | A published policy: what data, why, who receives it, how long, what the user controls | [Draft](relay-privacy.md), a section for each | **not published** |
| 4.2, 6.4 | The least data in; never precise location | No tool takes a place or coordinates | met |
| 4.4 | The sign-in says what is being allowed | The relay's own page | met |
| 6.1, 6.2 | Clear, distinct names; one tool, one operation; none needs another plugin | `relay.PUBLIC` | met |
| 6.3 | The three hints, each a plain true or false, and true to what the tool does | The test above; reasons in [the table below](#why-each-hint) | met |
| review | Answers hold only what was asked: no internal numbers, logs, or times "unless strictly required" | `publicview.HOW` names every field sent. Times stay where the answer means nothing without them: a sky reading, a session, a window | met; **a reviewer may query the times** |
| sign-in | OAuth 2.1, PKCE S256, `resource`, `iss`, a 401 that points to the metadata | `check.py`, `tests/test_chatlink.py` | met |
| sign-in | Each tool says it needs a sign-in (*summary*) | `securitySchemes` in `public_tools()` | met |
| submission | The address proved by a token | `relay.py challenge TOKEN` | ready |
| submission | Exactly five prompts that should work and three that should not, each run first, on every surface | `plugin.json` | written, **not run** |
| submission | A walkthrough film at an open address | | **not made** |
| submission | Privacy, terms, support and website addresses that open | | **not published** |
| submission | No password in the package | Checked by the test | met |
| submission | Limits (*summary*): name 30, short description 30, long 4,000, three prompts of 128, square icon of 48 or more | The test above | met |
| review | A project without EU data residency; no hurrying them; press@openai.com before any announcement | | the owner's |
| review | After listing: old values go on working while a change is checked; a new address means everyone signs in again | A change to `PUBLIC` adds, and does not rename | on listing |

### Why each hint
All thirteen: `readOnlyHint` true and `destructiveHint` false, as each looks something up or works it out, and nothing is changed, started or sent.
`openWorldHint` is true for `get_sky_now`, `get_night_plan` and `list_targets`, which ask public weather and sky services, and false for the ten that
read only the user's own telescope.

## Before every change to it, and before submitting

- [ ] (must) The rows above still hold, or are changed here with the code, with what shows it.
- [ ] (must) `tests/test_chatlink.py` passes, then `check.py` from outside once deployed.
- [ ] (must) A field newly sent, or newly kept, is on the privacy page first.
- [ ] (ours) A tool that could act on a telescope is never added at `/read`. It would be a new decision and a new review.
- [ ] (ours) Before submitting: the rules read again; every "not yet" above gone; and someone who did not write it holds the whole of it against
      this page and the companies' own.
