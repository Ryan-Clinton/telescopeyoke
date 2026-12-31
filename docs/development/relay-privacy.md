# Privacy: the TelescopeYoke connector (draft, not published)

*To go to https://ryanclinton.uk/projects/telescopeyoke/privacy/ on the owner's go. Checked against the code on 31 December 2026; a change to
`relay.py` or `publicview.py` that alters what is kept or sent changes this page first.*

This covers the connector that lets you ask Claude or ChatGPT about your own telescope, and the service that carries the questions. It is run by
Ryan Clinton, who wrote TelescopeYoke, free of charge. **Contact:** [to be settled].

**In short.** Your question's tool request and your telescope's answer pass through the service. It does not store them. It keeps what it needs to
connect your chat to your telescope and no one else's. You can delete that yourself at any time.

## What passes through

When you ask, your AI sends a request ("how is the guiding?") to the service, which passes it to your telescope's computer and passes the answer
back. An answer can hold: the state of your telescope and what is plugged in; the sky over it, and whether it is recorded as outside or indoors;
tonight's plan and targets; your imaging runs, guiding and results; and your telescope's pictures.

Your site's name and coordinates, and the names of nearby airports, are left out. **Your rough location could still be worked out** from what is
left, such as how high an object stands at a given time.

The requests are not the words of your conversation: the service never sees those. It is not encrypted end to end: whoever runs the service could
technically read what passes. It is not read, recorded or used for anything else.

## What the service keeps

| What | Why | How long |
|---|---|---|
| Your telescope's record: the name you gave it, a random ID, a fingerprint of its key, when it joined and when it last connected | to know your telescope | until you delete it; by itself after 7 days if no chat was ever connected, or 180 days without your telescope connecting |
| Each connected chat: Claude or ChatGPT, when it was connected and last used, and fingerprints of its sign-in tokens | to send its questions to your telescope only | until you or the chat disconnect it, or 60 days after it was last used |
| A log line for each request: the telescope's ID, the kind of request and how long it took. Not what was asked or answered | to find faults | until the server's log is full and the oldest goes, usually some weeks |
| Your internet address, only when a request is refused for coming too fast or fails | to stop abuse | 14 days |

No email address, account or payment details are asked for. Nothing is sold, used for advertising or used to train AI.

## Who else is involved

- **Anthropic or OpenAI**, whichever chat you use, receives your telescope's answers. Their own privacy policies cover what they do with them.
- **Cloudflare** carries the traffic, and a rented server runs the service.
- **Weather, satellite and star-catalogue services.** TelescopeYoke on your own computer asks these about your location to plan a night, connector
  or not. That goes straight from your computer to them, not through this service. `./ty services` lists them.

## On your telescope's computer

It keeps a log of what chats asked for, with the values given, up to about 2 MB. `./ty chatlink log` shows it. It is never sent to the service.

## What you control

On your telescope's computer:

- `./ty chatlink status`: the chats connected
- `./ty chatlink revoke`: disconnect one or all, at once
- `./ty chatlink newkey`: a new key, if you think yours has been seen
- `./ty chatlink off`: stop answering
- `./ty chatlink delete`: delete everything the service keeps of your telescope, its chats' connections, and the log on your computer. Log lines
  with its random ID go as the server's log rolls over

If your telescope's computer is gone, write to the contact above. You can also ask what is held about you, or complain to your data protection
authority (in the UK, the Information Commissioner's Office).

The connector is not meant for children under 13.
