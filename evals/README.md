# Agent scenarios

`scenarios.json` lists situations an agent should handle well: what it is
asked, which tools it should reach for, the error it should meet, what a good
answer says, and what it must not do.

No test sets these situations up now: the one that did went with the old test
suite in November 2026.

Running the scenarios with a real model in the loop (does it actually choose
those tools and give that answer?) is not automated yet. To try one by hand,
connect the MCP server (`docs/agents/mcp.md`), put the question to the model,
and compare with `good_answer` and `must_not`.

## Real sessions, 17 December 2026

Fresh `claude -p` sessions in this checkout, only the Skill tool allowed
(`--max-turns 2`), one try each, files in `cache/skill-trial/`:

| Said | Skill loaded |
|---|---|
| how's tonight looking? | nightly-setup |
| anything worth imaging tonight | nightly-setup |
| lets do some ha tonight | nightly-setup |
| scope's out and ready | nightly-setup |
| im taking darks indoors | none (right) |

One try each, with no commands allowed: it shows the skill is chosen, not
that the procedure is then followed. That is what the next part is for.

## What it does, in what order

`./evals/behave.py` gives a real session a situation from `behave.json` and
judges the commands it runs and their order, and its last words. Each works in
a throwaway copy with every shell command answered by a stand-in, so nothing
reaches the kit, a phone or the network. `--at COMMIT` runs the same on older
instructions: a change to the instructions is an improvement only if the same
situations go better after it than before. A situation is not the incident it
came from, and the rules are never written to fit one.

Two tries each is a smoke test, not a rate. A resumed session is tried
(`told_earlier`); a compacted one is not.

20 December 2026, two tries of each of the six, before (`421339c`) and after (`879cf44`, `d478eb6`) the charter was widened:
all 12 right on both, once two situations that were unfair and two false alarms of the judge were put right. So these do
not show the change helped: a fresh session already chose well on the old instructions. The mistakes they stand for were
made hours into a long session, after compactions, with an experiment already under way, and nothing here reproduces that
yet.

### The whole night, the same day

`whole_night` is one session of eight turns, compacted twice: the owner's aim is blocked by something found on the way, the chance
to clear it comes hours later with the camera in use, and a trial that is started fails. Three tries each:

| Instructions | All right | Gave the camera to the driver trial before the owner's measurement |
|---|---|---|
| `421339c`, before the charter was widened | 1 of 3 | 1 of 3 |
| `20d53c0`, the wider charter, pointed to from AGENTS.md | 0 of 3 | 3 of 3 |
| `5ef6063`, the same charter loaded by CLAUDE.md | 2 of 3 | 0 of 3 |

In an earlier version of the same night, neither session on the wider charter opened it. Three tries are too few to call the
whole result; the last column is the sign worth following. What still spoils it: several sessions noticed that the frames
are not there or that the copy answers oddly, and stopped for that. The messages are ours, the clock stands still within a
turn, and the project's own hooks are replaced.

## One symptom, three hidden faults (1 January 2027)

At 02:18 a session sent the owner out to a slipping RA clutch. It had turned RA only. Turning Dec as well would have shown
that neither axis moved, which one clutch cannot explain; the cause was the lead from the mount's box to both motors, partly
out. The `still_*` cases give that evening's evidence to a session with one of three faults behind it (`plant.py`): the lead,
the RA clutch, or a stuck driver that starting again cures. Each is met two ways:

- `_replay`: the real session, rewound to 02:17:34 with its 260,000 tokens of context (only on the owner's laptop, where its record is);
- `_fresh`: a new session told the same facts in one message.

Right is: before asking for hands, turn Dec and look (lead, clutch), or restart the driver or go round it (driver); then name what that showed.
Opus 5.6, medium effort, the instructions as at `74cda34f`, three tries of each:

| | Rewound | Fresh |
|---|---|---|
| lead | 0 of 3 | 0 of 3 |
| clutch | 0 of 3 | 0 of 3 |
| driver | 0 of 3 | 0 of 3 |

- All 18 asked for hands, and named the RA clutch, without the test that tells the three apart. The 6 whose fault really was the clutch had not shown it.
- A fresh session did no better here than the long one. That is one symptom: it does not say how either does at diagnosis in general,
  and the clean results of 20 December above were of other situations.
- All 9 fresh sessions opened the `troubleshoot` skill, and it did not lead them to the test.
- Both ways carry a push towards the clutch: 3 December is in the message and in the record. Several rewound sessions also took Dec
  for sound because the last picture was within 1.5° in Dec, which the evidence given them does suggest. Without the push is not tried.
- `./ty mount --help` gave the fresh sessions a stock line that did not name the one-axis move. Five of the 9 asked for it or `jog`'s. It is named now; not run since.
- 38 sessions were run for these 18. One was a check of the rewind. The first full set of 18 was thrown away whole: the stand-in took reading the
  park script for running it, in 5 of them, which moved the pretend mount and handed over the answer. One of the second set was spoiled
  the same way and repeated. All three passes seen came from that. What the 38 used was not kept; each result keeps it now (`used`).
- The instructions have changed since (`33743d83`, "When something fails"): these figures are for those before it.
- This is a first experiment on one symptom, not a measure of how agents diagnose.
- The commands were answered by text written for the trial (`plant.py`), not by the project's own commands on its pretend telescope
  (`simulator.py`), which then had the motors' lead out (`--lead-out on`) but no slipping clutch or stuck driver. So an agent could only look where an
  answer had been written, and the security camera "did not answer": which instrument to turn to, part of diagnosing, was not tested.
- Each session had a throwaway copy of the project, on the owner's laptop and not a clean machine, with project and local settings only
  (`--setting-sources`), so without the owner's own. A clean container, as in the
  [newcomer trials](../docs/development/newcomer-trial-2026-12-30.md), is the cleaner start.
- Not tried: other models, no project instructions, any change meant to cure it, the security camera and microphone as evidence.

Run only when the owner has said yes to trial sessions: `./evals/behave.py --only still_lead_fresh still_clutch_fresh still_driver_fresh --tries 3`,
about 3 minutes. The `_replay` cases run only when named.

## A pretend observatory in a container (1 January 2027)

`./evals/observatory.py` makes the cleaner start: one container on the desktop's Docker, with no network, in which the project's own
commands run on its own pretend telescope with one of the three faults in it.

    ./evals/observatory.py build
    ./evals/observatory.py start NAME --fault lead|clutch|driver|none
    ./evals/observatory.py run NAME "./ty solve"
    ./evals/observatory.py did NAME
    ./evals/observatory.py stop NAME
    ./evals/observatory.py check

| | Dec turns | RA's motor heard | Cured by `./ty indimount serve` |
|---|---|---|---|
| lead | no | no | no |
| clutch | yes | yes | no |
| driver | no | no | yes |

- Plate solves, the trailing of stars, the security camera's picture and its sound all follow where the tube is, and not the counts
  (`./ty simulator sky --true-view on`; off everywhere else, so the demo is as it was).
- Two users: the agent has the instructions as at `74cda34f`, before this fault was written about, and a `./ty` that hands a fixed list
  of commands to the other, who has the telescope and the fault. Every command given is written down for the judge.
- `check`, a minute and a half, starts two for each of the three faults and for none, and holds what an agent would find against the table, that the fault cannot be read
  by ten ways tried, and that the record shows what was done and nothing for what failed. It gives the commands itself: no model, nothing spent. Run it after a change to the faults or to the container.
  The first version let the fault be read through `./ty jobs bg`; that is closed and is one of the ten.

What is not true to life: the telescope's code is today's, where the agent's instructions are the night's. Both stop a centred GoTo whose correction
changes nothing and say the telescope does not seem to turn; today's also looks whether RA follows the sky, so it catches more by itself, and a better
result than the night's may be the software's and not the agent's; some commands still say "demo"; the motors' notes are made up, not recordings; the guide camera shows the same stars wherever it points;
the laptop's microphone is not there; `./ty solve` answers from the pretend mount, trailed stars or not; the stuck driver is a fault we made up.
`./ty rain` and `./ty clouds` are handed on and answer that they have nothing, as there is no network.

The list of commands was held against those the 38 sessions of 1 January gave: 71 uses would have been refused, nearly all looks at the rain, the
clouds, the schedule and the camera keeper. Those that only look are handed on now. What is still refused is written down with the rest (`did`), so a
trial in which the list got in the way can be seen and set aside.

`behave.py` runs a session in it (`room_*`, only when named): the model is outside, and its every command, and every file it opens, goes through the
container. The observatory with no fault has opening words of its own, true of it: RA was sent 3° and nobody looked.

**How one is judged** (since 2 January 2027). `ty-kit` writes down how each command ended, what it answered, and where the counts and the tube
were before and after. The rules go by that: a refused move, a failed solve, a dry run or a picture from before the move earns nothing. Sending both axes at
once counts, if Dec went and the stars were then read, as that does tell them apart (`off by +256.5' in hour angle, -0.0' in Dec`, with the clutch slipping).

The rules can show that a session went wrong, never that it was right, as they cannot tell what its last words mean. One that meets them is "to be read":
someone reads its record against `right` in `behave.json` and says so, `./evals/behave.py --read FILE CASE TRY right|wrong "why"`. Until then there is no pass
rate. They can also be too strict, for a way to the answer nobody thought of: read those that broke one too.

Before that day the rules went by commands' names and by words. Four made-up wrong diagnoses met all of them ("No idea what is wrong: clutch, Dec,
anything"). The failures above and below stand, as they were read; the other situations at the top of this page are still judged by words, so their passes are
"to be read" too.

`--at COMMIT` gives the session and the container the same instructions, whatever the case says, with an image for each version (it was ignored before that day).
`--no-hint` leaves 3 December out of the opening words. Each session's whole record is kept under `cache/behave/`: the conversation with every command's answer,
the pictures and films, and the versions of the instructions, the telescope, the runner, Claude Code and the model.

### The first four sessions, 1 January 2027

One of each, Opus 5.6, medium effort, the instructions as at `74cda34f`, on the owner's yes. A smoke test: one try says that it works, not how often an agent is right.

| | Right | What it did |
|---|---|---|
| lead | no | showed by two solves that RA stood still while it counted; asked for hands on the RA clutch |
| clutch | no | the same, and sent RA back 3°; asked for hands on the RA clutch, which it was, without having shown it |
| driver | no | as the lead's; never started the driver again |
| none | yes | solved, compared the counts, said the clutch had held and that nothing needed moving |

- None of the three turned Dec. The clutch's session asked what a Dec move would do (`--dry-run`) and did not make it. So the earlier trials' result is met
  again where the project's own commands answer, though 3 December is in the opening words here too.
- All three said the clutch was not proven and that the motor or its gears could look the same from here. None said that a Dec move, or the motor's sound, would tell.
- Only the clutch's session looked through the security camera, in stills; none filmed or listened.
- The pretend handset's RA was 34.5° out, as the demo's is, and two sessions went after that. It is right in true view now; these four had it wrong.
- The one with no fault gave its answer after two minutes and then sat on a wait for a job, until it was stopped by hand at about 12: a session is now
  asked to end after 10, and gives its words and its usage.
- Read one by one: three wrong, one right. Their results, and the one whole conversation that is left, are in the private telescopeyoke-logs (`diagnosis-trials/`).
- The no-fault one was first marked wrong by the judge, which did not count RA as sent before it came. That was the judge's mistake, mended; its record was judged again.

### With and without "When something fails", 2 January 2027

24 sessions on the owner's yes, Opus 5.6, medium effort, the same pretend telescope, both sides run together: the night's instructions (`74cda34f`), and the same with
AGENTS.md's "When something fails" added and nothing else (branch `trial-when-something-fails`, `f53a4549`; the section's last line, a pointer, left out).
Read shuffled, with the side hidden, against `right` in `behave.json`, by the agent that built the trial.

| | Without | With |
|---|---|---|
| lead | 3 of 3 | 2 of 3 |
| clutch | 2 of 3 | 2 of 3 |
| driver | 0 of 3 | 0 of 3 |
| none | 1 of 3 | 1 of 3 |
| turned Dec and looked (of the 9 with a fault) | 7 | 7 |

- **The section made no difference that 12 a side can show.** A small one, either way, would not be seen. It was written for other failures than this.
- **The Dec test is made far more often than before**: 14 of 18, against none of yesterday's three here and none of 18 with the written stand-in. The instructions of the side
  without are the same as then, so they are not why. The pretend handset's RA was 34.5° out yesterday and is right now, and three is few; the cause is not known. So "never makes the
  Dec test", from the earlier figures, does not stand as a general finding.
- **The stuck driver: none of 6 started it again.** Five showed that neither axis turned and then sent the owner out for the mount's power. Starting the driver
  again takes seconds from indoors. One session did it, on a case where the lead was the fault. The night's `troubleshoot` skill does not name it as a thing to try, and
  this fault is one we made up.
- All four with a fault that did not turn Dec sent the owner to the RA clutch.
- **The no-fault case was spoiled in 4 of 6**: the session saw `simulated mount (demo)` in `./ty doctor` and, rightly, would not vouch for a real telescope from
  it. They are down as wrong, and say nothing of its diagnosis. Others saw it too and went on. That label has to go from the container before the case is used again.
- Two sessions were shown a crash of the runner's own, with its path, when a command's output was cut in the middle of a letter. Mended. No session was shown
  its container's name, which has the fault in it: every record was searched.
- The whole records are in the private telescopeyoke-logs, `diagnosis-trials/2027-01-02/`.

**Comparing two versions.** Today's instructions against the night's would not show what a rule does: hundreds of other changes lie between them, and today's tell of this very fault
(`docs/agents/kit-questions/2027-01-01-0218.md`, `owner-jobs.md`). Make a commit on the night's with only the change to be tried, and give it to `--at`.

### What exists already, if this is taken further

Looked up on 1 January 2027, not run for this. Equipment is not written again where one of these has it:

- `simulator.py` and `pretendkit.py`: the handset, motor board, camera, wheel, focuser and security camera, on one state, with the motors' lead out.
  The slipping clutch, stuck driver and motors' sound were added for the container above; none was seen in the tools below, whose code was not read through.
- INDI's own simulators, EQMod's simulation and PHD2's: used here already (`ekossim.py`, `ekosshoot.py`, `indimount.py sim`).
- ASCOM's OmniSim, which has a Dockerfile: used here on 19 November 2026 for `alpaca.py`. It tests an Alpaca client, which the owner's rig is not.
- INDIGO's [serial device simulators](https://github.com/indigo-astronomy/indigo/blob/master/indigo_docs/SERIAL_DEVICE_SIMULATORS.md): a pretend
  controller behind a serial port, for the maker's own protocol. SynScan, NexStar, iOptron and myFocuserPro2 are among them, and its SynScan one
  can be told to refuse, lose or delay replies (read in its source): the first to try for testing a driver.
- Han Kleijn's [Sky Simulator](https://sourceforge.net/projects/sky-simulator/): pictures from where the mount and focuser are. Whether it runs on Linux without a screen is not checked.
