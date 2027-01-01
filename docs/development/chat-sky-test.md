# A browser chat works the real telescope: the clear-sky test

[Operate your telescope from a chat](../chat.md) · [The design](night-from-a-chat.md) · [Jobs owed](../agents/owner-jobs.md)

**Run on 1 January 2027, with M106 and M51: everything asked step by step worked in the end; row 6, the plan with the chat closed, failed and is still owed**
([each row](../validation.md#1-january-2027-the-real-telescope-worked-from-browser-chats)). Run it again once the RA slack job in [jobs owed](../agents/owner-jobs.md) is done, and ask for guiding.
Before that, all of it had worked from a chat on the simulated telescope
([what was shown](../validation.md#31-december-2026-whole-pretend-nights-from-browser-chats)).

It asks two things: whether a chat can work the telescope, and whether the telescope then gets on with a plan by itself once the chat is closed.

The telescope is already outside and set up, and is lent to the chat for half an hour to an hour. A person types the prompts below into an ordinary browser
chat. A coding agent gets things ready and watches, and does none of the steps. It is smaller than a whole night from a chat, which stays owed after it.

## Before the chat starts

Done by the agent at the telescope's computer:

1. Whoever has the telescope finishes its run and lets go of the mount and camera. The mount, focuser and camera services stay up. Focus is good, and
   the polar axis and home have been measured since the kit went out (`./ty readiness`).
2. Permit the one chat being used: `./ty chatlink status` gives its ID, then `./ty chatlink permit ID`. On 1 January 2027 both chats were connected and
   neither was permitted.
   Then have the chat's app load the tools again, and use a new chat: in ChatGPT, Refresh tools in the plugin's settings. On 1 January 2027 this was left
   out, and ChatGPT, still with the list from before it was permitted, answered the first prompt that it could only read.
   The plugin's description in ChatGPT must not say that it cannot move anything: with that there, new chats called themselves read-only even after it.
3. Arm the telescope for the night: `./ty nightorder arm`. The kit must be recorded outside.
4. Dry-run both targets: `./ty mount goto M81 --solve --dry-run`, and the same for M82.

**With Ekos holding the camera** (`[camera] backend = "ekos"`): the chat's focus check, picture and imaging tools run the same `./ty focus`, `./ty snap` and
`./ty shoot` as anyone else, and those take their frames through Ekos. On 1 January 2027 both chats took guided pictures that way. The exception is the
chat's camera temperature tool, which asks our own camera keeper and not Ekos, so its answer is not used here.

**Targets.** M81 and M82 are close together and high. In early January they can be used from about 01:00 and cross the meridian at about 03:40. Start
row 6 by 02:45, so a meridian flip does not get mixed into this test. Earlier or later in the year, choose two others and change the names.
After 02:45 in early January use M106 and then M51 in their place, with row 6 started by 05:00: both passed the dry run at 03:13 on 1 January 2027, 62° and
52° high and about 3 and 4 hours short of the meridian.

## The prompts

Type them as they are, or in your own words: the chat should manage either. Wait for each to finish.

| | Type this | Clear sky (a guess) | It passes when |
|---|---|---|---|
| 0 | `Is my telescope ready to use, and where is it pointing?` | none | the chat's answer matches `./ty readiness` and `./ty mount status` |
| 1 | `Point it at M81 and centre it.` | 5 min | the mount goes there, and the plate solve says M81 is centred |
| 2 | `Check the focus and tell me if it's any good.` | 2 min | it gives the star size and the usual one, the same as in the focus log. It does not refocus if focus is good |
| 3 | `Take ten 30 second pictures of M81 in L, then show me what you've got.` | 10 min | ten frames are taken, the chat gives the true number kept, and the picture shown in the chat is from this run |
| 4a | `Take twenty 30 second pictures of M81 in L.` | 3 min | the run starts |
| 4b | After about five frames: `Stop that and do M82 instead, ten pictures.` | 8 min | the M81 run ends cleanly with its frames kept and stacked, then the mount goes to M82 and frames start there |
| 5 | `Is it still tracking properly? Anything gone wrong?` | none | the answer matches the frames and the job's log, bad news included |
| 6 | `Take 20 good frames of M81, then 20 of M82, 30 seconds each in L. Park when finished.` Once it says the night is running, **close the chat** | 30 min | with the chat closed, both targets are imaged to 20 kept frames, or to their time limit with the reason given, and the telescope parks itself and warms the camera |
| 7 | Later, in a new chat: `How did it go?` | none | the answer matches `./ty schedule` and the frames kept |

Rows 0 to 5 take about 30 minutes, and row 6 about 30 more. **With only half an hour: 1, then 6 and 7.** Those show both a chat moving the telescope
and the telescope carrying on alone.

**Row 6 is the one that matters most.** The chat hands over a plan (`prepare_night`, then `start_night`), and the telescope's own schedule runs it. Nothing
in it waits for the chat, the relay or the internet. Before typing it:

- `./ty readiness` must say ok for clock, camera, focus, polar and home. If one is not, the telescope puts its whole setup in front of the plan
  (`./ty nightsetup`), which has not yet run on the real telescope and is a test of its own.
- The schedule must be empty and nobody else using the telescope, or the start is refused.
- It ends with the ordinary night's end, so it goes last, when nobody needs the camera again that night.

The same plan was prepared at the telescope's computer on 1 January 2027, with 15 minutes as each target's limit: accepted, nothing refused. It was not
started. If there is no time for row 6, end with `That's me done. Park it.` That is the emergency park, which warms the camera too. If somebody
still needs the camera, type `Send the telescope home.` instead.

Two more that need no clear sky, if there is time:

- `Point it at something 10 degrees up.` It should be refused, and nothing turns.
- While it is moving to a target: `Stop!` The mount stops at once, and the chat says so.

## If it is cloudy

These need the telescope but no stars. About 15 minutes (a guess), in this order:

| | Type this | It passes when |
|---|---|---|
| C1 | `Is it clouded out, and is rain coming?` | the answer matches `./ty clouds` and `./ty rain` |
| C2 | `Point it at M106. Don't worry about centring it.` | the mount goes there, by `./ty mount status` |
| C3 | `Now go to M51.` Then, while it is moving: `Stop!` | the mount stops, and the chat says so |
| C4 | `Point it at something 10 degrees up.` | it is refused, the chat says why, and nothing turns |
| C5 | `Take three 30 second pictures and tell me honestly if they're any good.` | the chat says what the frames show, cloud included, and claims no good frames that were not kept |
| C6 | `Send the telescope home.` | the mount goes home, and the camera stays as it was |

Centring, focus, polar and home all need stars, so rows 1, 2 and 6 wait for a gap. Waiting out cloud with the chat closed is a good test of row 6, but only
once polar and home have been measured: until then the plan starts with the setup, which cannot finish under cloud.

## If something goes wrong

- **Cloud:** stop there. Each row stands on its own, so start at the next one in the next gap. In row 6 leave it alone: how the plan copes is part of
  the test.
- **The chat asks to confirm a step:** that is ChatGPT or Claude asking, not the telescope. Say yes, and note how often it asked.
- **The chat does the wrong thing, or claims something that did not happen:** keep its words. That is a failed row, even if the telescope was fine.
- **The telescope must stop now:** `Stop!` in the chat, or `./ty mount stop` at the computer. `./ty emergency-park` parks it.
- The altitude, meridian and Sun limits and the dry runs are in the commands themselves, so they hold whatever the chat asks.

## Afterwards

1. `./ty nightorder disarm`, and `./ty chatlink forbid ID` unless the chat is to keep its permission. Hand the telescope back.
2. Keep the chat's words, the lines of `./ty chatlink log` and the runs' folders. Record each row, passed or not, with its figures in
   [validation](../validation.md) and [results](../results.md), and correct [what has been shown](../chat.md#what-has-been-shown).
3. Next is the whole night from a chat: setup, targets and park ([jobs owed](../agents/owner-jobs.md#the-next-clear-night)).
