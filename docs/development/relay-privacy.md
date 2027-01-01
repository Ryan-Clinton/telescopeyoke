# Privacy: the TelescopeYoke connector ([published](https://ryanclinton.uk/projects/telescopeyoke/privacy/) 1 January 2027)

*The text of https://ryanclinton.uk/projects/telescopeyoke/privacy/, live since 1 January 2027. Checked against the code and the running server on 31 December
2026, not by a lawyer. A change to `relay.py`, `publicview.py` or the server's logs that alters what is kept or sent changes this page first.*

> **Not open yet.** The connector is finished and being checked. No new telescope can join, and it is in neither company's directory. This page says how it
> will be from the day it opens; [the project page](https://ryanclinton.uk/projects/telescopeyoke/) will say when that is.

This covers the connector in Claude's and ChatGPT's directories that lets you ask about your own telescope and operate it, and the service that
carries the requests. Ryan Clinton, who wrote TelescopeYoke, runs it from the United Kingdom and is responsible for your data in it (the "controller").
**Contact:** [telescopeyoke@ryanclinton.uk](mailto:telescopeyoke@ryanclinton.uk).

**In short.** Your AI's request and your telescope's answer pass through the service, which does not store them. It keeps what it needs to connect
your chat to your telescope and no one else's. You can delete that yourself at any time.

## What passes through

Your AI sends a request, such as "get target: M31". The service passes it to your telescope's computer and passes the answer back. Both are held in
memory for as long as that takes, 90 seconds at most, and are not written down.

- **The request** is a tool's name and a few values: a target, a date, how many minutes, a setting. The AI chooses them, and they can include words you
  typed, such as what equipment you say you have. The service does not receive your conversation.
- **The answer** can hold: the state of your telescope and what is plugged in; the sky over it; whether you have recorded it as indoors or outside;
  tonight's plan; your imaging runs, guiding, schedule and results, with the names you gave them; and your telescope's pictures.
- **For a connection you have permitted to act**, answers also hold: how a task is going, in the telescope's own words; the devices plugged in to its computer
  and the programs on it; its settings for the optics, camera and imaging; what you said when setting it up; the equipment profiles KStars/Ekos has on that computer, by the names
  you gave them, with where they differ from TelescopeYoke's settings; its measured skyline; and pictures of
  what is round it, where you asked for them. The service adds nothing to your telescope's own record of what was done.

It is encrypted on the way, but not from end to end: whoever runs the service could technically read what passes. It is not read, recorded or used for
anything else.

### Where you are

Your site's name and coordinates are not sent, and nor are the names of the airports whose reports are used. Heights, times and tonight's plan are
worked out for a point up to about 40 km from you, so they lead there and not to your telescope. **Your region can still be worked out**, and
someone who collected the cloud and rain readings over many days and compared them with public maps could come closer. Those readings go only to
the chats you connect.

A connection you have **permitted to act** is told more: where the mount points, what is up from your telescope, and what its programs report as they run.
Your site's name and coordinates are still taken out, but **your position could be worked out closely from those**. Permit only one you would trust
with it.

## What the service keeps

| What | Why | How long |
|---|---|---|
| Your telescope's record: the name you gave it, a random number, a fingerprint of its key, when it joined and was last heard from | to know your telescope | until you delete it. It is also deleted once it is 7 days old and has no chat connected, or when it has not been heard from for 180 days |
| Each connected chat: Claude or ChatGPT, when it connected and was last used, and fingerprints of its sign-in tokens | to send its questions to your telescope only | until you or the chat disconnect it, or 60 days after it last renewed its sign-in. A chat in use renews it about once an hour |
| A one-time code's fingerprint | to connect a chat | 10 minutes at most |
| A log line for each request: your telescope's random number, the kind of request, whether it was answered and how long it took. Not which tool, what was asked, or the answer | to find faults | 30 days |
| Your internet address and the page asked for, only when a request fails or comes too fast | to stop abuse and find faults | about two weeks |
| What you write to the contact address: your email address, your words and anything you attach | to answer you, and put right what you report | see [If you write for help](#if-you-write-for-help) |

A fingerprint is a one-way code: the key or token can't be worked out from it. No email address, account or payment details are asked for. Nothing is
sold or used for advertising, and the service trains no AI with it.
No decision about you is made by a program.

You don't have to give any of this, but without your telescope's record and a chat's connection the service can't carry anything.

**Why the law allows it.** Carrying your questions and keeping your telescope's and chats' records is needed to give you the service you ask for
(contract). The logs are kept in the legitimate interest of keeping the service working and safe, and what you write for help in the legitimate interest of
answering you and mending what you report.

## Who else receives it

- **Anthropic or OpenAI**, whichever chat you connect, receives your telescope's answers because you asked it to. Its own privacy policy covers what
  it does with them, and where.
- **Cloudflare** carries the traffic to the service, and handles your internet address and what passes.
- **IONOS** rents out the servers, for the service and for its email. Both are in the UK.
- **Google**, only if you write to the contact address: a copy of your email goes to a Gmail account, where it is read.
- **GitHub**, only if you open an issue there. Issues are public, and GitHub's own policy covers them.
- **Weather, satellite and star-catalogue services** are asked by your own computer, connector or not, and are told your location or a point near it. That does
  not go through this service. `./ty services` lists them.

### Outside the UK

The service and its records are kept in the UK. These may handle what they receive in the United States or elsewhere:

| Who | What protects it |
|---|---|
| Cloudflare | It is certified under the UK Extension to the EU-US Data Privacy Framework, which UK law accepts as adequate protection. Should that lapse, the standard contract clauses with the UK's addendum. [Its policy](https://www.cloudflare.com/privacypolicy/) and [the clauses](https://www.cloudflare.com/cloudflare-customer-dpa/) |
| Google (your email to the contact address) | The same UK Extension, and standard contract clauses where that does not apply. [Its statement](https://policies.google.com/privacy/frameworks) |
| Anthropic or OpenAI (your telescope's answers) | They go there because you connected that chat and asked it: the service can't do what you ask without sending them. How they are protected from then on is in [Anthropic's policy](https://www.anthropic.com/legal/privacy) or [OpenAI's](https://openai.com/policies/privacy-policy/) |

## If you write for help

An email to the contact address is kept in the service's own mailbox, in the UK, and in the Gmail account it is copied to. It is kept for as long as it is
needed to answer you and to deal with what you reported, and is not deleted by a timer. Ask, and it is deleted from both. The mailbox's backups, also in the
UK, keep a copy for about six months more. It is used for nothing else and passed to nobody else. Leave out keys, passwords and where you live: they are not needed.

## On your telescope's computer

It keeps its own log of what chats asked for, with the values given, up to about 2 MB. `./ty chatlink log` shows it. It is never sent to the service. The numbers of the last 200 requests to act are kept there too, so that
none is done twice, and what you do with your telescope is in its own records as it always is.

## What you control

On your telescope's computer:

- `./ty chatlink status`: the chats connected
- `./ty chatlink permit` and `forbid`: which of them may act. None may until you say so
- `./ty nightorder arm` and `disarm`: when a permitted chat may move the telescope or use its camera
- `./ty chatlink revoke`: disconnect one or all, at once
- `./ty chatlink newkey`: a new key, if you think yours has been seen
- `./ty chatlink off`: stop answering
- `./ty chatlink delete`: delete your telescope's record, its chats' connections and your computer's log. Log lines with its random number go within
  30 days

You also have the right to ask for a copy of your data, to have it corrected or deleted, to have its use limited, to take it elsewhere, and to
object to its use. Write to the contact above, with one of the random numbers `./ty chatlink status` shows if you can: without one, your telescope
can't be told from anyone else's.

**A complaint** about how your data is handled goes to the same address. You will have an acknowledgement within 30 days, and be told what was found and
done. You can also complain to the [Information Commissioner's Office](https://ico.org.uk/make-a-complaint/), or to the data
protection authority where you live.

The connector is not meant for children under 13.

## The private connector

Someone can also add the service to their own chat by hand, at its other address, `/mcp`. That one sends more: whole answers, with the site's name and
coordinates, and what it may do is decided at the telescope. For it the service also keeps the list of tools each chat was offered, for as long
as the chat is connected. The rest of this page holds for both.
