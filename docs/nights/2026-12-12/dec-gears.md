# The Dec gears filmed while the LED was measured (12 December 2026, 19:38 to 19:51)

`landmark.py lash led --light --rate 120 --pulse 60 --pulses 15 --rounds 2`, all 60
pictures matched, with the Reolink filming both brass gears (20 frames a second;
`gearcam/dec-gears-1212/original.mkv`). No markers: the teeth were followed, each gear
compared still to still across every move. Per move: `dec-gears-moves.txt`.

| Reversal | `lash` lost | LED short of the motor over the leg | lower gear short | left after the lower gear |
|---|---|---|---|---|
| 1 (to minus) | 381" | 384" | 76" | 308" |
| 2 (to plus) | 339" | 341" | 65" | 276" |
| 3 (to minus) | 332" | 348" | 75" | 274" |
| mean | 351" | 358" | 72" | 286" |

- The upper gear turned its full amount (2.2 to 2.5 degrees) on every move, the first after each
  reversal included: no loss seen between the motor and it.
- The lower gear missed about one move's worth at each reversal, then turned normally
  while the LED stayed nearly still for several moves.
- So about four fifths of the loss is after the lower gear, a fifth between the gears.

Limits: three reversals; degrees turned into arcseconds by the first leg's average,
which began part way engaged; the gear is seen at an angle. The lower gear is taken to
be on the worm's shaft (its 1.15 degrees a move implies a 67-tooth wheel, near the inferred
65), not confirmed. The film does not separate the worm sliding along its axis, the
worm-to-wheel mesh, or anything beyond the wheel. `lash` read 287 to 313" on 11 December; why
tonight is higher is not known.

Scripts as run: `dec-gears-track.py`, `dec-gears-moves.py` (they read frames cut from the film
into `cache/gearwork/`).
