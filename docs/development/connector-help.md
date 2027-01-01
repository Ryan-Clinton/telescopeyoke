# Help: operate your telescope from Claude or ChatGPT ([published](https://ryanclinton.uk/projects/telescopeyoke/connector/) 1 January 2027)

*The text of https://ryanclinton.uk/projects/telescopeyoke/connector/, live since 1 January 2027: the documentation page both directories ask for. The "Not open yet"
box comes off when the relay is opened.*

> **Not open yet.** The connector is finished and being checked. No new telescope can join, and it is in neither company's directory. This page says how it
> will be from the day it opens; [the project page](https://ryanclinton.uk/projects/telescopeyoke/) will say when that is.

The TelescopeYoke connector lets you work your own telescope by talking to Claude or ChatGPT. Ask whether tonight is worth it, plan a night, start it,
point the telescope, see its pictures, change your mind, and park. The telescope's own computer does the work, so a night goes on with the chat closed.

**How far it is proven.** Claude and ChatGPT have run whole nights this way on a simulated telescope, and what
it puts right by itself has been shown there too. On one real telescope, on one night (1 January 2027), they centred targets, stopped a move when told, took
guided pictures, focused, measured the polar alignment and set the home position. The plan left to run there with the chat closed stopped before its first
picture, so a whole night on a real telescope has not been shown yet.

## What you need

- A telescope mount that [TelescopeYoke supports](https://github.com/Ryan-Clinton/telescopeyoke/blob/main/docs/hardware.md), and a computer beside it with
  [TelescopeYoke installed](https://github.com/Ryan-Clinton/telescopeyoke/blob/main/docs/first-night.md) and running.
- Claude or ChatGPT, on a plan that has connectors.

## Connect it

The application's Welcome screen has a button for each command below, under "Work it from Claude or ChatGPT".

1. On the telescope's computer: `./ty chatlink join`. It makes a key for this telescope and starts the link. Nothing is opened on your home network.
2. In Claude or ChatGPT, add TelescopeYoke. A page opens and asks for a one-time code.
3. On the telescope's computer: `./ty chatlink code`. Type the code it shows into that page, within ten minutes.

The chat can now **read**: tonight's plan, the sky, your imaging, guiding and pictures. It cannot move or change anything.

## Let it operate the telescope

Both are done at the telescope's computer. A chat cannot do either.

1. **Permit the connection, once:** `./ty chatlink status` shows its ID, then `./ty chatlink permit ID`. It covers every conversation you have through
   that connection, today's and later ones, until you take it back. Claude and ChatGPT are a connection each, and one you remove and add again is new.
2. **Arm the telescope,** whichever suits you:
    - **for every night:** `./ty nightorder arm --standing`, once. It holds whenever the telescope is recorded as outside, through restarts, until you
      turn it off. You need not come back to this computer for it. You, or a chat you have permitted, say when the telescope is outside or in.
    - **for one night:** `./ty nightorder arm`, with the telescope recorded as outside. It ends at 07:00 or the hour you give, when the night ends, when
      the telescope comes in, or if its computer restarts.

To take it back: `./ty nightorder disarm`, or `./ty chatlink forbid ID`. A night already running goes on; "stop" or "park it" ends that.

## The first moves, and every night after

**The first time**, on a set-up that has not moved this way before, watch a few moves from beside the mount: that each axis turns the way it should, and
no lead catches. `./ty nightorder arm --trial` is made for it, indoors: one hour, single moves only.

**After that a night needs nobody with it.** Started from a chat, it sets up, images, waits for cloud to pass, tries again what failed, and parks at the
end, with you asleep and the chat closed. Hands are needed only for what has no motor: the polar bolts, a lead, a cover, a focus knob.

## What it checks and puts right by itself

- **Where it is pointing.** It takes a picture and works out from the stars where the telescope really points, and corrects a target that is off centre.
- **A doubt about the mount.** If the mount did not turn as it was told, no chat can move it until that is settled. Ask the chat to **confirm the
  pointing**: it takes one picture where the telescope stands, and if the stars agree within 2°, the doubt is over and the night can go on. If they do
  not agree, or no stars can be seen, somebody puts the tube at home and records it at the telescope's computer.
- **A night cut short.** With standing arming, a night whose computer restarted goes on by itself, the setup first where it needs it. It does this only
  while it is still that night and the mount never lost its power, and it tries three times. Otherwise your phone is told why, if you set that up. It
  starts again once somebody is signed in to that computer, or at once where its programs are allowed to run without that.
- **A telescope left pointing.** With nothing asked for two hours, or as long as you say up to 12, it goes home. It goes home before it reaches a limit.

## Three to try

- "Is tonight worth observing, and what should I look at?"
- "Plan a night on M81 for an hour, then park."
- "How is my telescope getting on?"

## What it will not do

- Point within 40° of the Sun, below 20°, or beyond the mount's safe reach, whoever asks.
- Change your site, the mount's connection or speed, or which programs are used. Those are set at the telescope's computer.
- See your conversation. It gets a tool's name and a few values.

A chat only answers when you speak to it, so it will not tell you by itself that cloud has come or a night has ended. The telescope's computer deals with
cloud, and tells your phone of rain and faults, if you set that up. Rain is a warning: it does not stop or park the telescope.

**If that computer itself crashes or loses power while the mount is tracking, the mount goes on turning** (15° an hour) until its own power goes: no
program on a dead computer can stop it. If the computer comes back, it finds the mount again. If you want cover for that too, use a power switch for the
mount that turns off by itself when the computer stops answering.

## When something is wrong

| What you see | What to do |
|---|---|
| "The telescope's computer is not connected" | Its computer is off, asleep or offline. `./ty chatlink status` there. A night already running carries on without the chat |
| "This chat has not been permitted to do that" | Permit its connection: step 1 of [letting it operate](#let-it-operate-the-telescope) |
| It says the telescope is not armed | Step 2 there. One night's arming ends by itself. Standing arming waits while the telescope is recorded as indoors: say that it is outside |
| Arming is refused because the guard is not working | `./ty schedule guard --install`, once. It is what sees the telescope home if all else is lost |
| A move is refused | The answer gives the limit it met. Ask for something higher, or later |
| "Where the telescope points is in doubt" | Say "confirm the pointing". If the stars do not settle it: put the tube at home, then `./ty mount sethome` at its computer |
| A slow answer | Tonight's plan and the sky can take half a minute: they are worked out when you ask |
| The code is refused | It lasts ten minutes and works once. Make another |
| You want it to stop now | Say "stop" or "park it". At the telescope: `./ty emergency-park`, or the mount's power switch |

## Support

- A question, or something not working: [GitHub issues](https://github.com/Ryan-Clinton/telescopeyoke/issues). They are public, so leave out where you live.
- Anything private, or a security problem: [telescopeyoke@ryanclinton.uk](mailto:telescopeyoke@ryanclinton.uk).

One person looks after this, in spare time. `./ty doctor --report` on the telescope's computer writes a report to send with it, your site's name left out.

## Leaving

`./ty chatlink revoke` ends a chat's connection, and `./ty chatlink delete` removes your telescope from the service. What is kept, and for how long, is on the
[privacy page](https://ryanclinton.uk/projects/telescopeyoke/privacy/); the [terms](https://ryanclinton.uk/projects/telescopeyoke/terms/) are short.
