# States, errors and the envelope

## The envelope

Every `--json` answer, web API response and MCP tool result has this shape
(`schemas/envelope.schema.json`):

```json
{"schema_version": "1.0", "ok": true, "command": "status",
 "timestamp": "2026-10-03T22:14:31Z", "data": {}, "warnings": [], "errors": []}
```

`ok` is false exactly when `errors` is not empty. Each error has `code`,
`message`, `retryable` and `advice`.

## States

| Thing | States | Where |
|---|---|---|
| Mount, passive | `offline`, `connected` | `ty status` (does not ask the handset) |
| Mount, live | `slewing`, `tracking`, `stopped` | `ty mount status` |
| Camera | `offline`, `idle`, `capturing` | `ty status` |
| Imaging run | `idle`, `capturing`, `processing`, `finished` | `ty status`, `ty session` |
| Plate solver | `ready`, `unavailable` | `ty status` |
| Component check | `ok`, `warn`, `fail` | `ty capabilities`, `ty doctor` |
| Night | `GO`, `MARGINAL`, `NO-GO` | `ty night` |

The passive mount state is deliberately coarse. Whether it is tracking can
only be learned by asking the handset, and the read-only views never do that,
so they cannot disturb a command that is driving the mount.

## Error codes

Defined in `interface.py`; `schemas/errors.schema.json` lists them.

| Code | Retry? | Meaning |
|---|---|---|
| `MOTION_LOCKED` | no | A `MOTION_LOCKED` file blocks movement. Only a person removes it. |
| `NOT_READY` | no | `doctor.py --json`: a part named in `--need` (default the planner) is not ready; the failing checks are in `data`. |
| `SITE_NOT_SET` | no | `config.toml` still has the example location: `mount.py` will not use the mount until the person's own is set. |
| `HANDSET_NOT_ANSWERING` | yes | Handset off, on its start-up screens, or lead out. |
| `HANDSET_NOT_SET_UP` | no | Handset still shows its default date; it would move the mount wrongly. |
| `TARGET_UNKNOWN` | no | Not in the catalogue. |
| `TARGET_BELOW_ALTITUDE_LIMIT` | no | Under 20° up. |
| `NOT_POINTED_AT_SKY` | no | A frame meant to find stars (`snap.py`, `focus.py` without `--field`) with the tube at home, below 20°, behind the skyline, or its pointing unreadable (`mount.not_on_sky`). Point at open sky first; `snap.py --camera-test` for a frame not looking for stars. |
| `FOCUS_UNKNOWN` | no | A landmark picture asked for with the focuser at neither a landmark's focus nor the last star focus, or not where it was told to go (`focus.to_light_focus`). Focus on stars or sharpen on the light first. |
| `TARGET_BEHIND_SKYLINE` | no | Behind the measured skyline or a `[horizon] blocked` direction: `mount.py goto` and `point` refuse it unless a person adds `--behind`; the skyline survey and landmarks look there on purpose. |
| `GOTO_NOT_ARRIVED` | yes | The mount stopped more than 1° from where it was sent, by its own position read back after the slew; it proves the motors' count, not the tube (a plate solve does). |
| `TARGET_BEYOND_HOUR_ANGLE_LIMIT` | no | Further from the meridian than this mount's limit: 6 h, or what was measured on it, 7.5 h at most. |
| `TARGET_NEAR_SUN` | no | Within 40° of the Sun while it is up. |
| `ALTITUDE_OUT_OF_RANGE` | no | `point` needs 2° to 89°. |
| `SLEW_TIMED_OUT` | yes | The mount was stopped. |
| `GOTO_REFUSED` | yes | The handset would not accept the GoTo. |
| `MOUNT_IN_USE` | yes | Another process is commanding the mount (the message names it and its process). One command moves the mount at a time; a patrol's GoTos and runs count as the patrol. Let it finish or stop it, then try again. `./ty mount stop` always works. |
| `MOUNT_UNREACHABLE` | yes | `./ty mount stop` could not reach the mount by any link. Since 13 December 2026 it first tells the command holding the mount to stop (SIGTERM, which that command turns into its own stop). If the mount is still moving, switch it off. |
| `GUIDER_NOT_STOPPED` | yes | The mount was stopped through INDI, but a PHD2 that answered did not say within 5 s that it had stopped guiding (since 17 December 2026). Its pulses reach the mount without TelescopeYoke: stop it in PHD2 or close PHD2. |
| `MOUNT_NOT_MOVING` | no | The mount reported its moves as made, but the camera's view did not change (or a plate solve came back the same). The mount has been stopped. A person must watch one small move; if the tube does not turn, switch the mount off and on. |
| `FILTER_NOT_CONFIRMED` | yes | A light path with the filter wheel and no position the wheel confirmed (not answering, turning, still on its power-up turn), or not the filter the step asked for: no frame was kept. |
| `REFOCUS_NEEDED` | no | A filter change needed a focus offset that is not usable (fewer than three nights measured, or too spread), the focuser could not make the move, or the first frame after the change was wider than the last run in L by more than the tolerance; or a focus during a run (`refocus.py`) left the drawtube's place unknown. Focus with that filter in the light path (`./ty focus --auto`). |
| `CALIBRATION_MISSING` | no | Science (a difference image, photometry, a transit, a depth measurement) on frames or a stack from a camera with matched darks (the 183M) whose dark, flat, flat-dark or bad-pixel map is missing or does not match; the message says which. |
| `CALIBRATION_REFUSED` | no | The calibration frames asked for cannot be made as asked: the wrong kind for the camera, bright darks, a bias at zero, no darks for a bad-pixel map, no filter confirmed for a flat, the Sun up. |
| `PLATE_SOLVE_FAILED` | yes | Cloud, focus, or too few stars. Take a frame and look. |
| `NO_USABLE_FRAMES` | yes | Every frame was rejected, too few stars to stack in any, or no flat was kept. |
| `NO_SESSION` | no | No imaging run recorded yet. |
| `NO_SKY` | yes | The horizon survey saw no open sky high up, or too little light reached the camera for flats: cap, cloud or exposure; or the evening's setup had no stars by its time. |
| `NIGHT_NOT_STARTED` | yes | the night's schedule ended before its first step (no rain watch, say); the message has its reason. Nothing is being observed |
| `SETUP_STOPPED` | no | `./ty nightsetup` needs a person (the bolts, a lead, a fault twice over); the message says for what. The schedule does not try it again, tells the person and stops. |
| `NOT_ARMED` | no | A night may not be started or changed by `nightorder.py`: not armed at the telescope's computer, or that has ended (one night's: its hour, the night's end, the kit in, a restart; a standing one: only while the kit is not recorded out). |
| `NIGHT_RUNNING` | no | A night, or steps made at the telescope's computer, are already there: nothing was started. |
| `TASK_RUNNING` | yes | The same kind of work is going on for something else: ask again when it has ended. |
| `REMOTE_FAILED` | yes | The other computer given to `--on` could not be reached, or the work failed there. |
| `INVALID_REQUEST`, `INTERNAL_ERROR` | no | Bad arguments; unexpected failure. |

## Sizes

Answers are small by default. `ty session` gives counts and the newest
frame's quality; add `--frames N` for the last N frames. `ty targets` gives
ten; raise `--limit` only when needed.
