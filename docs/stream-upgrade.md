# Stream upgrade: telescope camera and conversation on air

**Status: built 17 December 2026 and tried on recordings of the night
before; not yet on air, and the camera not yet tried live.** How to run it is
[streaming.md](streaming.md); this page is the design and why.

Two new sources join the telescope's pictures: the Reolink camera (what the
telescope is doing) and the owner's conversation with Claude (why). The
existing renderer draws them and the existing director chooses between them.
No OBS, no screen capture, no second terminal.

## What was checked

| Question | Found |
|---|---|
| Can the conversation be read live? | Yes. Claude Code writes `~/.claude/projects/-home-facepipe-telescopeyoke/SESSION.jsonl` a message at a time. Typed messages carry `origin.kind` "human"; hook output, job notices and other sessions' messages carry another origin or `isMeta`. Claude's words are `text` blocks, apart from `thinking` and `tool_use`. Compaction carries on in the same file. The format is undocumented and may change with an update. |
| Is there one conversation? | No. On 16 December, 16:00 to 02:00 UTC, two sessions were in use: the imaging night (52 typed messages, 116 finished replies) and PHD2 development (8 and 10). "The newest file" would jump between them. |
| Is it readable as it stands? | Partly. The imaging session's replies had a median of 97 words, the development session's 305. 10 of the 52 typed messages carried long pasted reviews. |
| Does the camera's feed work? | It did on 12 and 16 December (`gearcam.py`, RTSP, H.264, 2560x1920 at 20 fps, with sound). On 17 December at 13:30 it was not on the network, so nothing was measured live. Decoding the full-size recording to 960 px at 10 fps took about half a core; the smaller "sub" stream should cost less, not measured. |
| What does it show at night? | With the spotlight on, the whole rig in colour. With the lights off (19:18 on 16 December), only the laptop's screen: the telescope cannot be seen. `LIGHTS_LOCKED` keeps spotlight and infrared off while imaging, because their light reaches the frames. |
| Is the framing fit to show? | Not yet. On 16 December the picture was upside down, and the glass doors and window, with the lit room behind them, filled its left side. |
| Is guiding on screen already? | Yes, for our own guider: `streamlook.guiding_now` draws the graph and RMS from `frames/guide/`. It does not read PHD2. |

## What follows

- **The camera is a setup, slew and parking source, not an imaging one.**
  During imaging it is dark, so it is not shown: no black inset.
- **The main picture follows what is happening.** The conversation, the
  camera or the sky takes the large place, whichever is the story then; the
  sky has it when nothing else is going on.
- **Setup goes on air in the new look** (the owner, 17 December 2026). It came
  off because a card or an empty screen was boring; the camera and the
  conversation replace that. Until they are built, setup stays off air as now.
  With neither to show (camera off or dark, nobody talking), it stays off air.

## Design

As built, in [streaming.md](streaming.md). What was settled on the way:

- **Long replies go up whole, in pages**, not their opening only: a conclusion
  often comes last.
- **No delay on purpose**, so what is said and what the telescope does are seen
  together. Pages go up at once until there is 30 s of reading on the screen
  (`AHEAD_S`), then as they are read. On the night of 16 December replayed (193
  messages, 464 pages), a message's first page was up in under a second for half and
  1 s for nine in ten, 78 s at worst (behind a long reply); the last pages of long
  replies took longer. The spelling check adds up to 4 s to what is typed, drawing about 3 s.
- **A failed or slow spelling check shows the message as typed.** The figures,
  the terms (gain, Dec) and nearly all the letters must match, or the original is
  shown: the model turned "doing gain 1500" into "doing again 1500".
- **The session is named by hand.** None named: no conversation.
- **What was pasted shows as "[pasted text]".** Claude Code marks it, so nothing
  has to be detected; unmarked, one pasted review would hold the screen for
  minutes as the owner's own words.
- **Messages typed while Claude works** are written differently in the session
  file (an attachment, not a message), and are read too.
- **The camera is shown whenever there is light to see by**, whatever the stage.
- **The full-size feed is read, not the sub stream**: cut down to the telescope,
  the sub stream would be too coarse. Not measured live. A dark feed is dropped
  after 20 s and looked at once a minute.
- **Places are never filtered.** Only passwords, keys and tokens are.

## Still to do

1. The camera live: it was off the network on 17 December. Then its crop
   (`[stream] camera_crop`, `camera_turn`) and the processor time beside a
   real run. In the trial, with a recording for the camera, the stream's
   helpers (encoding, the camera, the spelling) took about 1.1 cores and the
   stream itself 0.2.
2. The observing session naming itself in the `nightly-setup` skill, and the
   stream service started again on this code, once the owner has seen the look.
3. Radar, the horizon, and PHD2's figures once it guides for real.
