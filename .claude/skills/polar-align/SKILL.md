---
name: polar-align
description: Polar-align the mount by plate solving, telling the person which bolt to turn. Use when they ask to polar align, say the tripod has moved or its foot marks are lost, or as the polar step of nightly-setup. Needs focus first.
compatibility: telescopeyoke at the telescope with the mount and camera plugged in, focused, and a bright star in clear sky
allowed-tools: Bash(./ty polaralign --dry-run *) Bash(./ty polaralign --where) Bash(./ty mount status)
---

# Polar alignment

**With Ekos, where our own KStars is installed** (`~/kstars-dev/app`; the owner's rig, 28 December 2026), as focus is:

- **Measure**: from the field `./ty polaralign --where` names, `./ty bg polar -- ./ty ekosmount bolts --hands-off`. Three pictures,
  silent, about 2 minutes with the camera's handover; every place is checked against the limits, the Sun and the skyline before the
  first move, and it refuses if one is not clear (`--step 20` where its usual 30° is blocked). It keeps the result where
  `./ty readiness` reads it.
- **Over 10' on an axis**: `./ty bg polar -- ./ty ekosmount bolts`, the person at the bolts: it says each picture's numbers aloud
  ("up 1.2 east 2.3") as they turn, until the job is stopped; the last numbers are the ones kept.
- `./ty polaralign --step 20` straight after, the bolts untouched, is the outside check: when Ekos's figure is in doubt, Ekos will not
  run, or a test asks for it. Never first, and not every night. The two agreed within 2' on 28 December.

**Without our KStars** (any other rig): `./ty polaralign`, as below. When it is needed, focus first, what is said to the person, and
the 10' are the same for both.

Only needed when the tripod has moved or its marks are lost; otherwise the
last alignment stands, so say that and skip it. The method and its pitfalls
are in `docs/calibration.md` ("Polar alignment") and
`docs/agents/setup-routine.md` step 5.

1. Focus first (the `focus` skill): the measurement is three plate solves.
2. A bright star in a part of the sky they said is clear (Vega in autumn
   evenings): `./ty mount goto Vega --solve`. Loading this skill because
   they said the tripod moved is not a go to slew: the move runs under
   nightly-setup's rule for moves.
3. Measure at once: never wait for the person before the first
   measurement. Ask them to centre the two azimuth bolts only if a turn
   it asks for needs more room than the bolts have.
4. `./ty polaralign --step 20` (dry-run first) from the field
   `./ty polaralign --where` names, on the side whose 40° of turn is clear
   (12 December 2026: NGC 7789, east, 20° turns, about 1 minute, trusted).
   Only if the dry run says the turn is blocked, a smaller `--step`: under
   15° the answer is rough, so measure again at 20° from the other side
   before asking for a bolt turn. `./ty mount findhome` measures home, not
   the polar axis: never part of a polar check. Its moves are RA only: no
   Dec command between the three pictures. The tube may still shift inside
   the Dec slack as the load turns with RA; the counts cannot show that, and
   whether a take-up move first would help is untested.
5. After each round, tell them which bolt, which way and how far, in the
   program's own words, once. Never remind them to tighten: they tighten
   as they go.
6. Once they say they have turned it, run it again with `--turned` and
   what they turned, until it says to leave both axes (within 10' each). An
   altitude error under half a degree is reported as a figure, with no
   request to turn the bolts. If a turn "was not seen to move" or went the
   "wrong way", say so and measure once more before asking for another. A
   bolt repaired or replaced: `--bolts-changed`.

Report the final error and what it was at the start.
