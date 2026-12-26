# Telling the house when the sky turns

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

`./ty alert watch` changes a Philips Hue light's colour and speaks on a
Google Home or Chromecast speaker when cloud or rain arrives, and again when
the sky clears. It is for the person indoors while the laptop is out with
the telescope.

| What happened | Light | Speaker says |
|---|---|---|
| The run's stars have dimmed to 60% of their best | Orange | "Getting cloudy." |
| They have fallen to 20% | Red | "Clouded out. The telescope has lost the stars." |
| Rain is likely in the next hour | Blue | "Rain is on the way. Cover the telescope." |
| The stars have been back to 85% for five looks running, after cloud | Green | "The sky has cleared." |

Each is told once, when it changes. The light breathes in its colour for 20
seconds and is then put back as it was, unless somebody changed it
meanwhile, in which case it is left alone.

## What it goes by

- **An imaging run that is going**: the light of the stars measured in each
  frame, the last five set against the best the run has shown. This is real cloud, as the
  telescope sees it, and it is what "cloudy" and "cleared" mean.
- **Not when the kit is in.** A rain warning is not given once the kit is
  recorded in, on the owner's word (`./ty kitwatch --in`), and only then
  (the owner, 18 December 2026: only their word changes where the kit is; nothing read from USB, a park, the warm-up or the session ending).
- **Rain** has a watch of its own, from radar and a nowcast, which is what
  protects the telescope: [what it decides](#what-the-rain-watch-decides).
- **The forecast** (Open-Meteo, the planner's), for `./ty alert watch` alone: rain when the chance in this
  hour or the next is 50% or more. With no run going it may also say cloud
  is coming, when this hour is clear and the next is not. It never says the
  sky has cleared: only stars say that.

## Setting it up

The light needs nothing installed. Press the round button on the Hue bridge,
then within half a minute:

    ./ty alert pair
    ./ty alert lights

The speaker needs two packages, and then shows what it can find:

    sudo apt install python3-pychromecast python3-gtts
    ./ty alert speakers

Then name the two in `config.toml`:

    [alerts]
    light = "Living room lamp"
    speaker = "Kitchen speaker"

and try it:

    ./ty alert test cloud
    ./ty alert say "Hello from the telescope"

Other settings under `[alerts]`, all optional: `seconds` (20), `brightness`
(100), `restore` (true), `every` (60, the seconds between looks), `volume`
(0 to 1; left alone if not given), `speaker_address` (worth giving if the
speaker is not found by name), and a colour or sentence for any event, as
`cloud_colour = "Purple"` or `rain_words = "Get the washing in."`. Colours:
Green, Red, Orange, Yellow, Blue, Purple, Pink, Cyan.

## What to know

- The bridge's key is kept in `cache/hue.json`, which git ignores, readable
  by you only. Everything said to the bridge stays on your network.
- The bridge's certificate is kept beside the key when it is paired (or the
  first time it is asked, for an older pairing), and a bridge showing another
  is refused without being sent the key: the light is not changed, and the
  speaker still speaks. After the bridge is reset or updated, `./ty alert pin`
  keeps the certificate it shows now.
- The speech is made by gTTS, which uses an unofficial Google service and
  can stop working without notice. A sentence is rendered once and kept, so
  one that has been said before needs no internet. A speaker that fails
  never stops the light.
- The speaker fetches the sound from this computer: one file, at an address
  nobody could guess, for the seconds it takes to play.
- `--dry-run` on any command says what would be done and touches nothing.
- Proven on the real light and speaker: cloud and rain alerts changed a Hue
  light and spoke on a Google speaker, and the call at 04:59 on 20 October
  pulsed the house's lights, spoke and sent the phone message
  (`docs/validation.md`).

## Calling the person

`./ty alert call "words"` gets the person's attention when the telescope
needs their hands or eyes: every light on the bridge pulses (red where it
can), the speaker says the words, and they go to the phone by Telegram.
Every light, not only the one chosen for the sky, so it is used only when
the person has said so for that night (19 October 2026: alone in the
house, they asked for it).

## Only the living room, with people in the house

`./ty alert flash "Living room"` pulses green only the lights the Hue app
puts in that room, and says nothing on the speaker; `--dry-run` names
them. Lights are never picked by their own names: on 7 November 2026 the
first version picked every light whose name began "Living room", one of
those is in a child's bedroom, and it flashed there twice at night.

A cloud watch that calls only the living room, and only for a real
clearing: `./ty skywatch --until 02:00 --guide-check --flash "Living room"`.
`--guide-check` counts a clearing only when the guide camera finds its star
as well as the main camera seeing stars twice running: on 7 November thin
cloud gave the main camera 10 to 28 stars while the guide camera saw none,
and the lights were flashed for nothing. A deadline already past today is
tonight's (9 November: `--until 02:00` at 20:55 ended at once and flashed).

**Calls for the person are Telegram only.** `alert.call` (the schedule's fetch when a step fails twice) pulsed every light on the bridge, a child's bedroom among them, and spoke on the speaker; on 15 November 2026 at 21:58 it woke the children. The lights and the speaker now join a call only with `[alerts] call_house = true`.

## What the rain watch decides

One decision (`rain.warning_state`) serves the watch and the dawn flats:

| State | Meaning | Dawn flats |
|---|---|---|
| here | the radar composite, under 30 minutes old, has rain over the site | refused |
| due | the pySTEPS nowcast has rain over the site within 45 minutes, or the Met Office blend gives 60% or more in that time | refused |
| unknown | neither of those, and the radar is missing or over 30 minutes old, did not measure the site, gave no nowcast, or did not measure the sky the next 45 minutes come from | refused |
| dry | none of the above: a fresh radar picture with the site measured, and a nowcast that covers the next 45 minutes, neither with rain | allowed |

- "here" and "due" wake the person. An unknown look never clears a standing warning.
- The Met Office blend is not needed for dry. With it missing, dry rests on the
  radar and nowcast alone, which cannot see rain forming in place; the look says
  the blend is unavailable. The blend alone can say due, never dry.
- Three looks running with no radar, or with rain unknown, wake the person once
  too: rain is not being watched. The count starts again at the next look that can tell.
- A running process is not a working watch. Each look leaves a heartbeat with
  its state. `./ty readiness` says NOT when the last look is over 30 minutes
  old, the radar failed, or the state is unknown or missing; the schedule's guard
  replaces a watch that has stopped looking.
- With `--until in` it runs until the person says the telescope is indoors
  (`./ty kitwatch --in`). Parking, warming the camera and unplugging change nothing.

How well it warns is a replay of seven past days, not yet nights watched
([weather evaluation](development/weather-evaluation.md)).

## Waking the person: the bedroom light and the phone

A text does not wake anyone. `./ty rain --watch --flash ROOM --wake` does
two things on a rain warning: it pulses that Hue room's lights blue, and it
sends an urgent push by [ntfy](https://ntfy.sh) every minute, up to ten
times, until a button is pressed on the phone: **Silence 15 min**, **30 min**
or **1 hour**, with **2 hours** and **I'm up** on a second, soundless message
beside it (ntfy allows three buttons on one). A silence quiets the phone and
the lights; when it ends the alert rings again if it still stands. Silencing
"the rain radar cannot be read" never silences rain itself. "I'm up" stops
this alert, and the next change rings.

    ./ty alert ntfy     # makes a random topic (kept in cache/ntfy.json) and says what to subscribe to
    ./ty alert wake     # a test push

On the phone: install ntfy, subscribe to the topic it names on ntfy.sh, and
in that topic's settings allow it through Do Not Disturb. On Android the
sound is the phone's, not ntfy's: Settings, Apps, ntfy, Notifications, the
Max priority channel (it came silent: it only vibrated, 20 November 2026).
Leave ntfy's "Keep alerting for highest priority" off: with it on, I'm up
stopped the pushes but the phone rang on until the app was opened; the
push every minute is what keeps on at the person. The topic is the
only lock on ntfy.sh, so it is random and kept out of the repository, and
the words pushed say nothing of where the telescope is.
