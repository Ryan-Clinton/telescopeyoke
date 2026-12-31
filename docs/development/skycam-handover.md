# SkyCam: parked, and how to take it up again

[All docs](../README.md) · [What it is: the spec](../skycam-spec.md) · [Compared with other software](skycam-comparison.md) · [Outstanding tests](ekos-sky-test.md) · [Offering to KStars](offering-to-kstars.md) · [Offering to INDI](offering-to-indi.md)

**Parked since 30 December 2026, the owner's decision, until the security camera is back.** Its maker, Reolink, took it back for repair and is sending a
replacement ([owner-rig](../agents/owner-rig.md)). The camera's lens cracked in the fall of 27-28 December.

The owner's bounds, which stand: development goes on ahead of proof, but nothing is claimed before it; what is meant for KStars or INDI is written to their rules
from the first line; no cloud drawn in KStars; never park, home or warm the camera for cloud; the 183M is cooled at the start of the night and warmed at the end,
so the cooling on `clearing` stays off. Nothing is offered or sent without the owner's go.

## Two halves, and only one needs the camera

| | Needs the security camera | State |
|---|---|---|
| Our own watch, `skycam.py`: readiness, monitoring, diagnosis, recovery | yes | Built. Parked |
| 1. KStars: a refocus waits while the stars are gone | no | Written, passes on the simulators. One night left (S9) |
| 2. KStars: light frames that lost their stars are taken again | no | the same, both options on |
| 3. The camera's word holds Ekos's jobs | only for a real night | Needs no change to KStars. **Its three parts together passed on the simulators, 30 December** ([the spec](../skycam-spec.md), piece 3) |
| 4. INDI's Weather Watcher: how old a reading may be | no | Written; all 60 of INDI's tests built here pass. Not offered |

Pieces 1, 2 and 4 use nothing of this camera, so they can go on whenever a night or the owner's go allows.

## When the new camera is here, in order

1. **Set it up**: [owner-jobs](../agents/owner-jobs.md), "The security camera's cloud map", has the list (login, addresses, Wi-Fi on 2.4 GHz, lights off, card, the saved framings).
2. **Calibrate**, under a clear sky: `./ty skycam calibrate --sky "x,y x,y ..."`. The old map is marked out of date (`cache/skycam-moved`), so until then nothing places cloud by direction and a sky
   watch does not start the camera by itself. Stars can be counted meanwhile: `./ty skycam watch --sky "x,y ..."`.
3. **A whole night of it beside the telescope.** Its word for cloud agreed with the telescope in 49 of 52 looks; its word for clear has had the telescope beside it twice. That is the figure that is missing: false calls of
   clear, clearings missed, minutes gained (the spec, "Order of work", 1 to 4, says what each phase owes).
4. **A second look before it calls clear**, about 20 seconds after the first: 3 of 9 calls of clear were gone at the next look. Not built. Decide it on step 3's night.
5. **With Ekos**: the watch's own file (`cache/skycam-weather.txt`) given to Weather Watcher, on a night. The driver's settings are below.

Later, not started: the guide star's brightness as a check on the camera's word for cloud (needs nights with both); another camera, or the laptop's webcam, which has seen no star so far.

## Weather Watcher's settings for our file

Under Options and Parameters of INDI's Weather Watcher; the whole file is `trial/ekos-watcher/config.xml` (there with a quicker clock, for the test).

| Setting | Value | Why |
|---|---|---|
| Watch file | the full path of `cache/skycam-weather.txt` | |
| Keywords | Clouds `clouds`, Forecast `unknown`; separator `=` | |
| Critical | Clouds and Forecast | |
| Clouds, OK from, to, warning | 10, 100, 100% | below 10 good, 10 to 100 a warning, never an alert |
| Forecast, OK from, to, warning | 0, 2, 75% | unknown is a warning of its own |
| Max age (our version 2.4 only) | 360 s | as long as our own answers last; without it a watch that died on `clear` stays clear for ever |

In Ekos the weather is then a warning: a job that is due waits, one that runs goes on, and the mount is not parked. On this rig Ekos's weather control is off, as an alert parks: leave it off until step 5.

## Where everything is

| What | On the laptop | In the private repository `Ryan-Clinton/kstars-bolt-guide` |
|---|---|---|
| Piece 1, six commits on KStars `34915ba` | `/mnt/storage/kstars-dev/sky/kstars`, `refocus-wait-for-stars` (`3f4b194e5`) | the same name |
| Piece 2, on top of it | `capture-needs-stars` (`0923b6adc`) | the same name |
| A test of KStars's own: a job waits out a weather warning | `weather-warning-test` (`69631171a`) | the same name |
| The joint test: camera's file, Weather Watcher, Ekos. Ours only, not to be sent: it needs our driver | `weather-watcher-try` (`718f327fc`) | the same name |
| Piece 4 | `/mnt/storage/kstars-dev/sky/indi`, `weather-watcher-max-age` (`a7c7295`) | the same name, as patches and whole files |
| Manual pages, KStars's and INDI's | `/mnt/storage/kstars-dev/sky/docs` (`ekos-refocus-wait-for-stars`, `ekos-capture-needs-stars`), `/mnt/storage/kstars-dev/sky/drivers-docs` | `skycam-papers`, `*.bundle` (`git fetch FILE.bundle BRANCH`, in a clone of theirs) |
| The programs that ran the trials, the settings' picture, every look kept | `cache/skycam-compare/`, `cache/skycam*.jsonl` | `skycam-papers`, `trial/` and `records/` |

To build: KStars's tests, `KSTARS_DEV=/mnt/storage/kstars-dev/sky KSTARS_APP=~/kstars-dev/app ./ty kstarsdev build TEST` (about seven minutes on the SSD, 35 from nothing on the spinning drive with the laptop busy); run one with
`python3 cache/skycam-compare/uitest.py PROGRAM FUNCTION`, never two at once. INDI's: `bash cache/skycam-compare/indibuild.sh`.
All of it is on the spinning drive since 31 December 2026, to leave the SSD room; `test_starcountmonitor` was built and passed there. That KStars build is kept (`kstars/build-testing`), INDI's is not.

## Before anything is offered

- **Pieces 1 and 2**: S9, a night of broken cloud with Ekos taking the pictures and both options on; then bring them up to KStars of the day, build it whole, and the owner's go. Piece 2 goes after piece 1.
- **Piece 4**: nothing is left to test that INDI asks for. INDI's server tests were not built (this computer's build leaves the server out), and it has met no real weather station: say both. Then the owner's go.
- NINA has plugins that do much the same as pieces 1 and 2 ([the spec](../skycam-spec.md), "What NINA's plugins do"): name them, and claim nothing as new.
- All go through `./ty offer` ([how](offering-upstream.md)).

## Questions still open

- Ekos says the weather is a warning, not that a job waits for it. A line in its log would help; not written.
- An expired reading is a warning, as Ekos starts jobs when the weather is idle. INDI's developers may prefer a state of its own; that would need a change in KStars too.
