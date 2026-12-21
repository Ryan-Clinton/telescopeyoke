# Storage: where the data lives, and how it should be managed

Measured 21 December 2026. Findings first, then the proposed design. Nothing has been
deleted under this plan yet: the deletions it proposes need the owner's go.

## Findings

### The laptop (acquisition), 233 GB disk, 36 GB free

| What | Size | Notes |
|---|---|---|
| `frames/` | 45 GB | every night's raw lights since October, with each session's stack and record; nothing removes them |
| `cache/` | 12 GB | |
| `web/` | 4 GB | finished pictures |
| `calibration/` | 0.4 GB | the master darks and flats |

**The laptop's `frames/` is the only original of every observation.** No verified copy
exists anywhere else. The desktop holds copies of the frames it was sent for pictures, but
they are not checked against the originals and not every session is there. Imaging
already stops when the laptop's disk is full (`shoot.disk_full`), but nothing warns before
that.

### The desktop's own disk (C:, WSL `/`), 1007 GB, 32 GB free (97% full)

Under `~/telescopeyoke-laptop/`:

| What | Size | Notes |
|---|---|---|
| `freetools/site-siril.moved/` | 256 GB | the picture data folder from before it moved to D: on 10 December; left behind |
| `work/` | 111 GB | picture working folders; 83 GB of it one failed M81 run of 11 December |
| `freetools/stars/`, `ds-site/`, `am-site/` and the rest of `freetools/` | ~140 GB | November's image-processing research |
| `training/`, `igaps/` | 61 GB | denoiser research |
| `dec-lash/` | 36 GB | Dec investigation captures |
| `remote/data/` | 36 GB | `restack.py --on desktop`'s copy of frames |

Six of the night's pictures failed on 20 December because this disk had no room
(each needs 46-51 GB of working space).

### The archive on D:, 2.8 TB, 708 GB free

| What | Size | Used by |
|---|---|---|
| `site-siril/` | 158 GB | **the desktop's picture data folder** (`freetools/site-siril` links here; `run-picture.sh` sets `TY_DATA` to it). Every picture run copies its frames and masters into `site-siril/frames` and `calibration`, and writes `web/` and `pictures/` |
| `catalogues/` | 22 GB | Siril's local Gaia catalogues, for plate solving (Siril's own config) |
| `desktop-2026-11-21/` | 70 GB | moved off the desktop by hand on 21 November |
| `cache/` | 35 GB | copies of the laptop's cache |
| `frames/` | 10 GB | Moon and lucky-imaging videos |
| `training-data-sources/` | <1 GB | where the deleted training sets came from |

So D: is in use every night, but only as the picture pipeline's scratch copy of frames, not
as an archive: nothing records what is there, checks it, or decides what stays.

### The picture code on the desktop

`picture.py` sends the current commit to the desktop (`git archive HEAD` into
`freetools/pipe-siril`) at the start of every picture run. The desktop's copy is still the
one from 20 December 22:35 (checked by its checksum and the absence of `tidy_work`): the
cleanup fix (4faed32) reaches it with the next picture run, not before.

## Proposed design

Three places, each with one job:

1. **The laptop: acquisition.** Tonight's and recent nights' frames, the calibration
   library, and what the night needs. Nothing on it is the only copy for long.
2. **D:\telescopyokearchive: the archive.** The master copy of every observation, kept
   for good, and what is made from it that is worth keeping.
3. **The desktop's own disk: working space.** Temporary, and cleaned automatically,
   whether the job succeeds or fails.

### The archive's layout

| Folder | Holds | Kept |
|---|---|---|
| `observations/TARGET/SESSION/` | the raw lights of every session, exactly as taken, with the session's own records (`frames.jsonl`, `frames.json`) | **for good**: never deleted by any script |
| `calibration/` | the master darks, flats and bias, and the raw frames they were made from | for good |
| `products/` | the stacks (`combined-*`, `final.fits`), mosaics and finished pictures | for good; small |
| `science/` | photometry, light curves and results (SignalSearch, Tabby's Star, the nova patrols) | for good |
| `catalogues/` | Siril's Gaia catalogues | while Siril uses them |
| `inventory.jsonl` | one line per archived session: target, session, frame count, bytes, a SHA-256 of every file, when it was archived and verified | the index |

SignalSearch's `ssy-*` targets, Tabby's Star and the nova fields (M31, M33) are
tagged in the inventory as programme data, so a listing of what is irreplaceable is one
query.

### How data moves

- **Archiving: a new command, `./archive.py`**, run by the night's end after the pictures,
  and by hand. For each session not yet archived, it:
  1. copies it to `observations/` (rsync over SSH);
  2. checks every file's SHA-256 on the desktop against the laptop's;
  3. writes the inventory line, only once all of them match.

  A copy that fails the check is said on the phone and tried again; it is never recorded
  as archived.
- **Leaving the laptop.** A session's raw lights are removed from the laptop only when
  it is in the inventory as verified, is more than 30 days old, and the laptop is below
  its free-space floor (below). The session's stack and records stay on the laptop.
  Before removing anything, the command checks the archive's copy against the inventory
  again.
- **Retrieval.** `picture.py` and `restack.py --on desktop` read frames from
  `observations/` on the desktop instead of rsyncing a second copy into
  `site-siril/frames`. The laptop sends only what the archive does not have yet.
  `stacking.py` on the laptop reads a session no longer held locally from the archive over
  SSH, with the same SHA-256 check.
- **Desktop working space.** `work/` is cleaned by `picture.py` (4faed32: on failure too,
  and leftovers over six hours old at the start of each run). The same applies to any
  other job that makes working copies.

### Capacity

One check, run by the night's end and by `./doctor.py`: free space on the laptop, the
desktop's disk and D:. It tells the phone when any is below its floor, before a job fails:

| Disk | Floor | Why |
|---|---|---|
| laptop | 20 GB | two nights' frames |
| desktop's disk | 60 GB | the largest picture's working space so far (51 GB) |
| D: | 200 GB | months of nights |

`picture.py` already refuses a picture without the room it needs. The check makes that a
warning in the evening rather than a failure at 22:30.

### Duplicates

A read-only report, using SHA-256 checksums against the inventory: every file on D: and in
the desktop's `~/telescopeyoke-laptop` that is a byte-for-byte copy of an archived one.
Nothing is deleted on a name, a date or a belief that another copy exists. A file is a
duplicate only if its checksum matches an archived, verified file.

### Clearing what is there now

These need the owner's go, folder by folder, once the duplicate report has run:

- The desktop's disk: `site-siril.moved` (256 GB), the research folders (~240 GB), and
  `work/M81-M82-OSC-20261211-060719/OSC` (79 GB, frame copies; cleared by the next picture
  run under 4faed32).
- D:'s `site-siril/frames` (132 GB): becomes `observations/` once each session in it is
  verified against the laptop's originals. Sessions found only there are archived, never
  deleted.
- D:'s `desktop-2026-11-21` (70 GB) and `cache/` (35 GB): each file checked by the report.
