# 9 December 2026: what went wrong

Three failures in one evening, the same failure each time: the agent
acted (ran, patched, redesigned) instead of first working out what the
situation was and what the smallest step to the answer was.

## 1. Centring the LED: 21 minutes for a 2-minute job (16:10-16:31)

The owner could see the LED doughnut at about 16:10. The agent ran the
search and the centring script again and again (eleven runs since 15:49),
patching the code after each failure, without once looking at the picture
itself. When the owner said the automation had failed and to put it on the
LED, the agent started the search again. Done by hand at 16:30: one
picture, one move worked out from the scene's known mapping, one focus
step: under two minutes.

Changes: `ty bg` refuses an agent's third start of a command that failed
twice in 40 minutes unless `--new` says what is different; a nonsense axes
mapping (outside 150-2500 px a degree) is refused; `centre_light` makes one
move by the kept mapping first and measures afresh only if that does not
bring the light halfway in.

## 2. Four clues to see that two requests were impossible (about 18:14-18:20)

After the owner tightened the worm end plug, the agent asked him to say if
the Dec axis felt stiffer or the motor laboured. Neither could happen: he
had not moved the tube (the scope was still on the LED) and the motor was
not running while he was there. Asked to think about it, the agent
proposed new sensors, a live-watch command, a park and a stall test, and
changed the job queue on a guess, before going back over its own words
against what had physically happened.

## 3. A drag check redesigned with the owner outside in the rain (18:24-18:44)

The owner went to stand beside the mount to watch for rain while the plug
setting was checked for drag. The question: is the firm plug too tight?

| Time | What the agent did | What was wrong |
|---|---|---|
| 18:25 | A fast check (1 min) and a guide-speed check (said 6 min) | The guide-speed check, 12 moves of 30" a leg, stayed inside the 370" slack: it could never reach engaged gears. Not noticed when designed. |
| 18:28 | The guide-speed check stopped: light "lost" | A real fault (the tracker's box smaller than the LED). The agent fixed the code and reran while the owner waited. |
| 18:31 | Saw the legs were too short; offered to leave it | Right to say so; the design should have been right the first time. |
| 18:33 | The owner said do the right test; the agent ran 2 rounds of 24 moves each way, 96 moves | Most of those moves cross the slack again, already measured that evening. Smoothness with engaged gears needs one direction only: about 15 moves past the slack, about 6 minutes. |
| 18:33 | Said it would end about 18:45 | Not worked out from the pace already measured (18 s a move): it was 29 minutes, ending 19:02. Corrected a minute later. |
| 18:37 | Reported the moves uneven (16-38" for 30") and said "±6" of guiding jitter" | No guide-speed measurement had ever been made, so nothing to compare with: the check could not say whether the plug was too tight. The jitter claim was not established either: the figures are the spread between moves, not the motion during one. |
| 18:44 | The owner: park it | Parked at once. |

What should have happened at 18:24: say in two lines that the only answer
available tonight to "too tight?" was the fast check plus what he could
hear, since there was no guide-speed baseline; offer the 6-minute
one-direction smoothness check as the first point of that baseline, its
time worked out from the measured pace; and keep the messages short, since
he was reading them on his phone in the rain.

## Why

- The tests were designed to cover everything (both directions, several
  rounds, reversals) instead of the least that answers the question asked.
- No test's length was worked out before it started, though the pace had
  been measured all evening.
- Whether a test could answer the question at all (a baseline to compare
  with) was not asked before starting it.
- The owner's time outside, the rain and the phone screen were known and
  did not shape the plan.
- Code was fixed during a visit when the visit's question did not need it.

## Changes

- `landmark.py lash --dry-run` says how long the run will take from the
  measured pace (checked: 50 min for the 240-move run that took 49; 26 min
  for the 96-move check that took 29).
- How the agent works (no code can enforce it): before any test while the
  owner is at the mount, say in one or two lines on a phone screen the
  question, whether this test can answer it tonight, and how long it takes;
  run the least that answers it; fix code afterwards, not during the visit.
