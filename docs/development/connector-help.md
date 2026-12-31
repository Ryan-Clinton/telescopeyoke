# Help: operate your telescope from Claude or ChatGPT (draft, not published)

*To go to https://ryanclinton.uk/projects/telescopeyoke/connector/ on the owner's go: the documentation page both directories ask for. The numbered
steps hold once the relay is open.*

The TelescopeYoke connector lets you work your own telescope by talking to Claude or ChatGPT. Ask whether tonight is worth it, plan a night, start it,
point the telescope, see its pictures, change your mind, and park. The telescope's own computer does the work, so a night goes on with the chat closed.

**How far it is proven.** Claude and ChatGPT have run whole nights this way on a simulated telescope. No chat has moved a real one yet.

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

1. **Permit that chat, once:** `./ty chatlink status` shows its ID, then `./ty chatlink permit ID`.
2. **Arm the telescope, each night:** `./ty nightorder arm`, with the tube at its home position and the telescope recorded as outside.

For a first trial indoors, `./ty nightorder arm --trial` instead: one hour, single moves only, and the telescope stays recorded as indoors.
Watch the first few moves of a new set-up from beside the mount, and know where its power switch is. To take it back: `./ty nightorder disarm`, or
`./ty chatlink forbid ID`.

## Three to try

- "Is tonight worth observing, and what should I look at?"
- "Plan a night on M81 for an hour, then park."
- "How is my telescope getting on?"

## What it will not do

- Point within 40° of the Sun, below 20°, or beyond the mount's safe reach, whoever asks.
- Change your site, the mount's connection or speed, or which programs are used. Those are set at the telescope's computer.
- Leave a telescope pointed and forgotten: with nothing asked for two hours, it goes home. That is done by the telescope's computer.
- See your conversation. It gets a tool's name and a few values.

It does not watch the weather for you in the chat: a chat only answers when you speak to it. Rain is told to your phone, if you set that up.

**If that computer itself crashes or loses power while the mount is tracking, the mount goes on turning** (15° an hour) until its own power goes: no
program on a dead computer can stop it. Do not leave a tracking telescope for hours where you could not get to its power switch.

## When something is wrong

| What you see | What to do |
|---|---|
| "The telescope's computer is not connected" | Its computer is off, asleep or offline. `./ty chatlink status` there. A night already running carries on without the chat |
| "This chat has not been permitted to do that" | Step 1 above |
| "Not armed" | Step 2 above. Arming ends by itself |
| A move is refused | The answer gives the limit it met. Ask for something higher, or later |
| "Where the telescope points is in doubt" | The mount did not turn as it was told. Look at it, put the tube at home, then say so in the chat |
| A slow answer | Tonight's plan and the sky can take half a minute: they are worked out when you ask |
| The code is refused | It lasts ten minutes and works once. Make another |
| You want it to stop now | Say "stop" or "park it". At the telescope: `./ty emergency-park`, or the mount's power switch |

## Leaving

`./ty chatlink revoke` ends a chat's connection, and `./ty chatlink delete` removes your telescope from the service. What is kept, and for how long, is on the
[privacy page](https://ryanclinton.uk/projects/telescopeyoke/privacy/); the [terms](https://ryanclinton.uk/projects/telescopeyoke/terms/) are short.
Help: [GitHub issues](https://github.com/Ryan-Clinton/telescopeyoke/issues). A security problem, or anything private: [telescopeyoke@ryanclinton.uk](mailto:telescopeyoke@ryanclinton.uk).
