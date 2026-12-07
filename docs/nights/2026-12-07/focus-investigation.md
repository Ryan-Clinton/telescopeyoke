# Why the motor focus was "forgotten" on 7 December 2026

The owner asked (7 December 2026, about 17:45) for a root-cause investigation
of that evening's focusing failures: why an established capability, the
motor autofocus, looked forgotten. This is the evidence, the causes and what
was changed. Sources: the session transcript
`~/.claude/projects/-home-facepipe-telescopeyoke/ade09692-….jsonl` (09:43 to
17:39, the session that ran the telescope), the job logs under
`cache/jobs/20261207-17*`, the focus log `183m/cache/focus-log.jsonl`, and
every session transcript of the 8 days before.

## What happened (times UT, 7 December)

| Time | What was run | What came of it |
|---|---|---|
| 15:20 | `./landmark.py sharpen adtbox` (daylight, the ADT box 28 m off) | sharpest at −4854; on 6 December the same box focused at −3954 by the counter |
| 16:40 | `./focuser.py move -- -1643` to the alarm light's kept focus, −6497 | the LED found |
| 17:32 | Owner: Dec motor off, rebalanced; "stars are out … quick polar align check" | |
| 17:32:53 | `./focuser.py move 8192`: back to +1695, the last star focus by the counter | no star check made |
| 17:33:50 | `./mount.py goto "NGC 7789"`, then `./polaralign.py` queued after it | slew fine |
| 17:34:29 | polar check, first picture | "no solution"; refusal said "cloud, or something in the way" |
| 17:34:42 | **`./focus.py`** with no option, as `starfocus` | the **spoken hand aid**, not the motor: HFR 28–32 px, 2–8 stars, peaks 41–43 counts |
| 17:36:05 | aid stopped; `./focus.py --help` read; `./focus.py --auto --quiet` started | stop left "could not restore 2×2 binning (now 1×1)" |
| 17:36:24–17:37:57 | autofocus far search: in 128/256/384 → doughnuts 55, 63, 114 px; out 128/256/384 → 370, 126, 168 px | "No stars measure here, near or far out of focus" |
| 17:38 | autofocus's last frame | no stars at all: cloud (the satellite had mid and high cloud at 100%) |

The session's explanation at 17:34 ("today's work on the drawtube end must
have shifted it") was **invented**: the owner worked on the Dec motor and the
balance that day (11:52, 14:09, 17:32) and said nothing of the drawtube.

## 1. Historical competence

The command for star focus with the motor has been `./focus.py --auto` from
18 November. Every real run in December used it, run as a job:

| Night | Job | Result |
|---|---|---|
| 1 Dec 20:08 | `focus.py --auto` | focus at +6404 (counter), HFR 1.77 |
| 1 Dec 23:15 | `focus.py --auto` | +6526, HFR 1.56 |
| 3 Dec 22:10–22:39 | `focus.py --auto` ×5 | far search ended at smallest rings; then "no stars measure"; a crash (FileNotFoundError); two later ran |
| 5 Dec 17:20 | `focus.py --auto` | +1598, HFR 1.63, then a TypeError at the end (fixed since, 528f5ae) |
| 5 Dec 21:39 | the run's own refocus (`refocus.py`) | **+1693, HFR 1.5**: the last star focus |

So the command was neither lost nor changed. Nothing changed in the focusing
code since 5 December except the fixes for those crashes.

## 2. Knowledge and documentation

The right procedure is written down, correct, and in three places:
`.claude/skills/focus/SKILL.md` ("Measure first, always": `--check`, then
`--auto`), `.claude/skills/polar-align/SKILL.md` step 1 ("Focus first"), and
`docs/agents/owner-rig.md` "Focus" ("While the CH340 is plugged in, the motor
does the focusing", `./focus.py --auto`). The guard's own refusal for a
sweep says "Focus with ./focus.py --auto".

**None of it was read.** The session made no Skill call for focus or polar
alignment and did not open either SKILL.md or owner-rig's Focus section. It
had been running for eight hours on Dec-drive work and had been summarised
three times (12:21, 14:36, 16:19). After a summary, nothing read before it is
in the context.

Two things in the documentation pointed the wrong way:
- `focus.py`'s own usage text listed `./focus.py --motor` as "the motor
  focuser does it", the one mode the guard refuses, and did not list `--auto`.
- The owner's rig had never been confirmed as having the motor focuser in
  `ty onboard` (`kit()["motor_focuser"]` is `None`), so even the focus
  skill's first step would have asked.

## 3. Command selection

At 17:34:42 the session ran plain `./focus.py`, after writing in the same
message that "the motor focuser is refocusing". It did not check the command
first. Plain `./focus.py` is the spoken hand aid: it reads star sizes aloud
for a person turning the knob. The interface made this easy: the same script,
with no option, does the hand job on a rig that has a motor, with nobody at
the telescope. It then read `--help`, which led with `--motor`, before
finding `--auto`. **The command was guessed, not verified.**

## 4. Operational awareness

- **Restoring +1695.** This was the right figure by the record (the 5 December
  21:39 focus was +1693), not "yesterday's focus after today's mechanical
  work". Nothing mechanical touched the focus train that day.
  The figure was right but **the counter is not trustworthy**: the same box
  at 28 m focused at −3954 on 6 December and −4854 on 7 December, 900
  half-steps apart, after tens of thousands of half-steps of daylight sweeps,
  some lifting the drawtube outward (the known weak direction,
  `docs/focuser.md`). So a count can be wrong by hundreds of half-steps after
  a day of landmark work. The procedure's answer is the one already written:
  measure first (`--check`), and never assume. That check was skipped.
- **Plate solving first.** The polar check was queued straight after the
  slew with no focus check. The polar-align skill's step 1 is "Focus first".
  When the solve failed, `polaralign.py` said "cloud, or something in the
  way", whatever the picture showed. The reason was never read from the
  picture itself.

## 5. Error handling

- **The aid (`starfocus`)** was stopped after 80 s (wrong mode). It measured
  HFR 28–32 px from 2–8 stars at peaks of 41–43 counts: stars present but
  faint and far out of focus, or dimmed by thin cloud.
- **Autofocus** ran to its end and **failed**. It was not restarted. Its far
  search moved only ±384 half-steps. It stopped each way on "two readings
  above the smallest" (in: 55 → 63 → 114 px; out: 370 → 126 → 168 px).
  Readings that jump about like that in one direction (370 then 126) are not
  a curve: by 17:38 the frame had no stars at all, so cloud was taking the
  stars during the search. Whether the focus at +1695 was truly out, or the
  stars were only bloated by cloud, **is not settled by this evidence**: the
  aid's HFR 29 px is far from the usual 1.5–2, which points to focus, and the
  later frames point to cloud as well.
- **The binning warning** was checked, in the code rather than taken on
  trust. `Camera()` puts the camera on 1×1 every time it opens
  (`camera.py`, `_open`), and each command then asks for its own binning
  (`cam.use(profile)`; the plate solve's `solve_frame` asks for "solve" and
  puts "imaging" back). The failed restore happened in the stopped aid's own
  process and cannot carry into the next command, which opens the camera
  afresh. The autofocus that followed took normal frames. Harmless, by the
  code; not separately tested on the camera.
- **The polar retry** (`polar2`) was queued after the aid, fired when the aid
  was stopped, and was turned away (camera busy). `polar3` was held when
  autofocus failed. Nothing ran unfocused after 17:34.

## 6. Wider implications

The same pattern, measured over every session in the 8 days before (real
hardware runs, demo runs left out):

| Command run on the telescope | Sessions | …that had read its procedure |
|---|---|---|
| `focus.py` | 16 | 4 |
| `polaralign.py` | 10 | 3 |
| `shoot.py` | 25 | 3 |

This is not one forgotten command. **The procedures are kept as skills that
are read only when the agent chooses to read them, and most sessions never
do.** They act from what is in the conversation, and long sessions are
summarised several times, so what was read early on is gone. Slewing came
through because its rules (dry run first, at once) are in `CLAUDE.local.md`
and `AGENTS.md`, which are loaded into every session and every summary.
Focusing, polar alignment and imaging procedures are not.

The operational knowledge is not lost from the repository. It does not
reach the moment of action unless the agent goes and fetches it.

## 7. Root causes

| # | Cause | Kind |
|---|---|---|
| 1 | Procedures live in skills that load only on the agent's initiative; 75–88% of sessions running these commands never read them; summaries drop what was read | context loss, architecture |
| 2 | The agent guessed `./focus.py` instead of checking it, and started a plate solve with no focus check | agent decision |
| 3 | Plain `./focus.py` is the hand aid even on a motor rig; its usage text advertised `--motor` (refused) and not `--auto` | interface design, documentation |
| 4 | `polaralign.py` blamed cloud for every failed solve, whatever the picture showed | software defect |
| 5 | The rig was never confirmed as a motor-focuser rig in `ty onboard` | configuration |
| 6 | The agent invented a cause ("drawtube work") for the bad focus instead of saying "unknown" | agent decision |
| 7 | The focuser counter drifts (900 half-steps on the box in a day) and frames do not record the focuser position, so it cannot be traced | hardware, record-keeping |
| 8 | Cloud arriving at 17:34–17:38 | the sky |

## Corrective actions (made 7 December 2026)

1. **The procedure arrives with the command** (cause 1). A new guard rule,
   `procedure-first` (`.claude/hooks/guard.py`), refuses `focus.py`,
   `polaralign.py` and `shoot.py` on the hardware until the session has read
   that command's skill since its last summary: a Skill call, or the file
   opened or printed whole. A path only mentioned does not count. Dry runs,
   `--help`, `--where`, the demo and `schedule.py add` pass. It costs one
   read of a page, about a second.
   Shown: `tests/test_guard_procedure.py` (6 tests). Replayed on the real
   transcript of the 17:34 session, `./ty bg starfocus -- ./focus.py` is
   refused with "read .claude/skills/focus/SKILL.md first". This is not a
   detector after the fact: the wrong command does not run.
2. **Plain `focus.py` refuses on a motor rig** (cause 3). With the motor
   focuser confirmed, `./focus.py` with no option refuses and names
   `--check` and `--auto`. The hand aid there is `./focus.py --hand`. The
   usage text now leads with `--auto` and no longer offers `--motor`. Shown:
   `tests/test_focus_knowledge.py`.
3. **A failed solve says why** (cause 4). `mount.unsolved_why` measures the
   picture that did not solve. It reports no stars (cloud), stars out of
   focus against the usual best (with `./focus.py --auto` as the next step),
   or sharp stars (too few, or a bad hint). `polaralign.py` and
   `mount.py sync` put it in their refusal. Shown: three synthetic fields
   (sharp, bloated, empty) in `tests/test_focus_knowledge.py`.
4. **The focus skill** lists `--auto --dry-run` and `--check` as its tools
   (it listed `--motor --dry-run`), and says what plain `./focus.py` does on
   a motor rig.
5. **Owed** (in `docs/agents/owner-jobs.md`): the owner to confirm the motor
   focuser once (`./ty onboard --confirm motor-focuser`, cause 5: the owner's
   answer, not given for them); `FOCUSPOS` in every frame's header and the counter
   drift measured against a fixed target (cause 7).

Not changed, and why: the far search's stop rule. Today's readings were
spoiled by cloud. Widening the search on this evidence would be a guess. Its
next failure in clear sky is the evidence to change it on.

The polar alignment is not closed by any of this: it waits for clear sky.
