# Stream upgrade: telescope camera and conversation on air

**Status: proposal, 17 December 2026. Nothing here is built.** The stream as
it runs is [streaming.md](streaming.md).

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

**Conversation** (`broadcast/conversation.py`)
- Follows one named session: the one that starts the streams, changed by command.
- Shows typed messages and Claude's text. Leaves out thinking, tool calls and
  results, code blocks, job notices, hook text, other sessions' messages and
  pasted blocks (the typed words round a paste stay).
- A long reply shows its opening paragraphs, word for word, and stops at a
  paragraph's end. Nothing is summarised.
- The owner's spelling and punctuation are tidied by a small model; the
  session file is never touched. If that fails or is slow, the message is held back.
- Anything matching a value in `.env` or a stream key, or shaped like a token,
  password or address, holds the whole message back.
- Messages go out about a minute late, so `./stream.py hide` can stop one
  before it is seen. Hidden stays hidden until `./stream.py show`.
- An unknown file format shows nothing, and says so in the log.

**Telescope camera** (`broadcast/scopecam.py`)
- One ffmpeg reads the sub stream on its own thread at 5 fps, without sound,
  reconnecting by itself. The stream never waits for it.
- Turned the right way up and cropped to the telescope, leaving out the doors
  and windows. No crop set: not shown. Too dark or stale: not shown.
- It never changes the camera's lights.

**Director**
- Slewing or parking: the camera, when there is light to see by.
- Setup: camera and conversation together; focusing and
  polar alignment keep their own looks.
- Imaging: the sky large and the conversation beside it. While the conversation
  is active, or a problem is being worked on, the conversation is large and the
  sky small; it goes back when the talk quietens.
- Cloud: conversation and cloud map.
- Test mode keeps everything off air, as now.

**Location.** The owner's location is not private (20 November, 2 December
2026), so the ban in `stream-look.md`, `streaming.md`, `live-page.md`,
`stream.py` and `serve.py` goes. Local time, weather, cloud map, radar and
horizon may be shown. Unvetted candidates' positions stay off air: that rule
is about false claims, not the place.

## Order

1. The location rule out of the code, docs and tests.
2. The conversation, against last night's session file, in both formats.
3. The camera, once it is powered and its crop set.
4. The director's scenes, and setup let on air (`onair.set_up`), with `./stream.py preview` and `scenes`.
5. CPU, video encoder and network load beside a pretend run; then on air.
6. Local time, cloud map and radar. PHD2's figures once it guides for real.
