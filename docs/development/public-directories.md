# Being listed in Claude's and ChatGPT's directories

[Operate from a chat: the guide](../chat.md) · [A night from a chat](night-from-a-chat.md) · [Roadmap](../roadmap.md)

**Status, 31 December 2026: looked into, nothing submitted.** The aim would be that someone finds TelescopeYoke inside the AI
they already use, pairs their own telescope and asks about it, with no server of their own. It depends on a relay that
strangers can join, which is [not planned](../roadmap.md) unless the owner decides otherwise.

The rules below were read on that day from the pages linked at the end. Both change; read them again before submitting.

## Which connection

One shared relay at one address. Both directories take that from an individual. An address for each customer needs
Anthropic's Verified label, which cannot be applied for, or an established relationship with OpenAI. `relay.py` is already
the shared kind: every token belongs to one rig, and a question goes to that rig alone. So the listing needs no new
architecture, only what is missing below.

## Against the published requirements

| Requirement | Whose | Here |
|---|---|---|
| Who may submit: a paid Claude plan; a verified individual or business | Anthropic; OpenAI | possible for one person; OpenAI's identity check not done |
| Public HTTPS, Streamable HTTP | both | met |
| OAuth: PKCE S256, discovery, registration (DCR), rotated refresh tokens, `iss` in the answer | both | met in `relay.py`, and real chats of both have signed in |
| A title, and true hints, on every tool | both | met since 31 December: there were no titles, tools that reach the internet said they did not, and tools that replace a setting said nothing of it |
| Tool names of 64 characters at most; errors that say what is wrong | Anthropic | met |
| A tool's description says what it does, and does not direct the AI; no fetching instructions to follow | Anthropic | **not met as they read it**: `get_procedure` hands over a procedure to follow, and several descriptions tell the chat what to do first |
| Answers no longer than the job needs | Anthropic | doubtful: the night's plan is tens of thousands of characters |
| Privacy policy: what is collected, why, who receives it, how long it is kept, what the user controls | both | **missing**. The draft in the site's repository is about the YouTube sign-in only and is not live |
| Terms of service, support address, website | OpenAI (Anthropic: support, documentation) | **terms and a support address missing** |
| The reviewer signs in to a demo account with a login and password, sample data in it, nothing more to configure | OpenAI; Anthropic for Verified | **not met**: sign-in is a one-time code made at the telescope's computer. It needs a reviewer's sign-in tied to a pretend telescope that is always running |
| Proof of the domain at `/.well-known/openai-apps-challenge` | OpenAI | not served; a few lines in `relay.py` and its nginx file |
| Five prompts that should work and three that should not, a recorded walkthrough, a reason for each hint | OpenAI | not written; the chats of 31 December are the material |
| Complete, not a trial or a demo | OpenAI | **the limit on what can be claimed**, next section |

Neither directory's published rules mention telescopes, hardware or physical movement, for or against. That is not permission.

## What could honestly be listed

On a real telescope a chat reads and cannot act; everything that acts has run on the pretend telescope only. So a first
listing would be **a reading assistant for your own telescope**: tonight's sky, plan, guiding, imaging run and results. The
pretend telescope is what a reviewer signs in to, never what the listing promises. Control is added, as a change both
directories would review again, once it has worked on a real telescope ([the order](night-from-a-chat.md#in-order)).

It is also only of use to someone who has TelescopeYoke running, and nobody but the author has yet.

## What is missing, in order

1. **A new rig getting its own key**, from `./ty chatlink on`, with a limit on how many one address may make, unused ones
   dropped, and a way to delete a rig and all that is kept of it. Today `relay.py add` is typed on the server.
2. **The relay read by someone else for one rig reaching another's**, before a stranger's telescope is on it. It has tests
   for this; it has had one real rig.
3. **Privacy policy, terms and a support address**, on ryanclinton.uk. The policy has to say that whoever runs the relay
   could read what passes through, including where a telescope is, and that it keeps each rig's name, its tool list and
   the times it was connected.
4. **The reviewer's sign-in**, and a pretend telescope for it on a server, apart from every real rig.
5. **A reading edition of the tools**: descriptions that only describe, `get_procedure` left out, shorter answers.
6. The submission itself: OpenAI's identity check, the prompts, the recording, the icons.

1 to 5 are software and pages. 6 is the owner's own name and accounts. Being listed also means looking after other
people's connections for as long as it is listed: faults answered, security problems mended promptly, and both told of
material changes.

## Sources

Anthropic: [directory policy](https://support.claude.com/en/articles/13145358-anthropic-software-directory-policy),
[checklist](https://claude.com/docs/connectors/building/review-criteria),
[submission](https://claude.com/docs/connectors/building/submission),
[publishing](https://claude.com/docs/directory/publish),
[test accounts](https://claude.com/docs/connectors/building/testing).
OpenAI: [guidelines](https://developers.openai.com/apps-sdk/app-submission-guidelines),
[submission](https://developers.openai.com/apps-sdk/deploy/submission),
[server review](https://developers.openai.com/plugins/deploy/app-review.md),
[sign-in](https://developers.openai.com/apps-sdk/build/auth),
[templates](https://developers.openai.com/plugins/build/plugins.md).
