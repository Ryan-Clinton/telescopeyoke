# Storage: where the data lives, and how it should be managed

What is worth keeping, and for how long, is proposed in [storage-lifecycle.md](storage-lifecycle.md).

The findings were measured on 21 December 2026 and are dated history; the disks as they are now are
`python3 ~/common/storage/diskkeep.py status`, on each computer. The design below them is built, and what is not
is under "Deferred".

**Correction, 25 December 2026.** On the 21st the desktop was said to be handled when only the picture runs'
own frame copies were: about 500 GB of older data was still on it, the capacity warning and duplicate report were
"next" and written on no list, and nobody picked them up. The disk keeper (below) does those jobs now.

## Findings

### The laptop (acquisition): two disks

| Disk | Size | Holds |
|---|---|---|
| internal (`/`), 233 GB, 36 GB free | `frames/` 45 GB of its own, `cache/` 12 GB, `web/` 4 GB, `calibration/` 0.4 GB | tonight's and recent sessions, and every session's records and stacks |
| storage disk (`/mnt/storage`), 508 GB free | `telescopeyoke/frames/`, 218 GB | the raw frames of every stacked session |

`storage.py --processed` runs every hour (the `ty-archive` systemd timer) and **moves** a
stacked session's raw frames to the storage disk once nothing has been written in it for
12 hours (one never stacked, after three days, since 25 December): copied, synced to disk, checked by SHA-256, and a link left at the old path, so
everything that reads `frames/` still finds them (11,723 frames moved so far). So `frames/`
holds 223 GB counting what its links point to.

**Every observation has one copy only.** A moved session's frames are only on the storage
disk; a recent one only on the internal disk. Both disks are in the one laptop. The desktop
holds unchecked copies of the frames it was sent for pictures, and not of every session.
Imaging stops when the internal disk is full (`shoot.disk_full`), and `schedule.py show`
warns when it is low.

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

## The design

Three places, each with one job:

1. **The laptop: acquisition and the originals.** Its internal disk for the night and
   recent sessions; its storage disk for older raw frames (`storage.py`, as now). Nothing is
   removed from the laptop by this design: the originals stay there until an independent
   backup of them exists (below).
2. **D:\telescopyokearchive on the desktop: a second, checked copy** of every session and
   of the calibration library, on another computer: `backup.py`.
3. **The desktop's own disk: working space.** Temporary, cleaned automatically by the job
   that made it, whether it succeeds or fails.

### backup.py (built, 21 December 2026)

For each closed session (nothing written in it for two hours), and the calibration library:

1. A SHA-256 manifest of every file is made here, following `storage.py`'s links, so it is
   of the frames themselves.
2. rsync copies the session into `.staging/` on the archive. An interrupted copy stays
   there and is finished by the next run.
3. The manifest is checked here again (a file changed during the copy stops it), then on
   the desktop with `sha256sum -c`, and the file count compared.
4. Only then is the staging folder renamed into `observations/TARGET/SESSION/`, with its
   `MANIFEST.sha256`, and a line added to `inventory.jsonl`. A folder already there with a
   different manifest is refused and said, never replaced. A crash between the rename and
   the inventory line is found by the next run (the manifest is there and matches).

The calibration library is kept as `calibration/DATE-DIGEST/` snapshots, a new one only when
any file in it has changed, so the masters every session was measured with stay.

Each run also re-checks the ten folders verified longest ago (`backup.py verify N`); a
failure goes to the phone. The inventory is an index: `backup.py rebuild` remakes it from
the manifests. Session records (`session.json`, `frames.jsonl`, `frames.json`) are copied
with the frames. SignalSearch's `ssy-*`, Tabby's Star and M31/M33 are marked as programme data.

The night's end starts it as its own job, beside the pictures and not after them, once the
camera is warming: a failed picture never stops the backup, and the backup never holds the
park, the warm-up or the indoors report. It deletes nothing anywhere.

The first run copies all 223 GB (226 sessions), which takes D: from 708 GB to about 485 GB
free. Once it is verified, D:'s `site-siril/frames` (132 GB) duplicates it, and the picture
pipeline can read the archive instead (below).

**Since 26 December 2026 it covers everything that could not be made again, every day.** Until then it held only the
sessions and `calibration/`, ran only at a night's end, and took an unreachable desktop for an empty archive.
Now `backup.py` also keeps `library/` on the archive, file by file: Moon and planet stacks (not their raw videos), single frames,
target stacks, finished pictures, the skyline, the 183M's calibration, and the records in `cache/`. Each file is
checked by SHA-256 on the archive; a changed file's former copy stays in `library-versions/` for 90 days; a file
gone from the laptop stays in the library. About a thirtieth of it is read again each run. The `ty-backup` timer
runs it at 12:15 each day (`./ty backup --install`; not while the camera or mount is in use), beside the night's end.
A late or failed copy is made again by the hourly mover, and the phone told if that fails ("Ready for a night", below). Not in it:
`config.toml` and key files (they hold secrets), and scratch folders under `cache/`.

### Desktop working space (built)

`picture.py` removes each filter's frame copies when its stack ends, in success or failure.
Each run marks its folder with its process (`OWNER`); a run's first step removes frame copies
only from folders whose owner has gone and that nothing has touched for six hours, and counts
only what was really removed. `--plan` removes nothing. The desktop receives the code with
every picture run (`git archive HEAD`); checked by checksum on 21 December after 5388856.

### Ready for a night, without the owner (28 December 2026)

Why it kept failing: every rule named what it covered, so whatever was not named stayed (about 50 GB of stacks, film,
test data and working files); each part reported that it had run, not that there was room; and the disk keeper's
warnings went to the owner's phone with nothing set to act on them. The laptop's disk reached 95%.

- **Covered unless named.** The hourly mover (`storage.py --processed`) takes every data file of 1 MB or more that
  nothing has written for three days, in any folder, new ones included. What stays is a list: `STAY_IN` and `STAY_KINDS`
  in `planning/disk.py` (programs, records, live databases, the calibration masters and the skyline). The daily copy to the
  desktop takes the same files, so none has one copy only; raw videos (`.ser`) are still the exception.
- **It acts on low space.** Under 60 GB free it takes files a day old, then two hours old, before anyone is told.
- **It judges the outcome.** Each hour, after moving, `ready()` asks whether there is 50 GB for a night, both disks are
  there, the desktop's copy is under 30 hours old and the mover itself has been finishing. A late copy is made there and then.
  `./ty storage --ready` says it, and `./ty readiness` has it as a line.
- **The phone is told only what it could not put right**, once, in the three hours before sunset; at once under 20 GB.

Not covered: what is outside this project's folder (the KStars builds, Steam, music), which `diskkeep.py` lists.

### Deferred

- **Removing originals from the laptop.** Not until an independent backup exists: D: and the
  laptop are two computers in one house. Until then `storage.py` keeps moving frames between
  the laptop's two disks only, and nothing deletes them.
- **Processing from the archive.** While the originals stay on the laptop, every session is
  where `picture.py`, `photometry.py`, `restack.py`, `remote.py` and `patrol.py` look for it
  (the links included). A shared way to find a session in the archive is needed only when
  something leaves the laptop, and comes with that step. The picture pipeline reading the
  archive in place of its own copies in `site-siril/frames` comes once the first backup
  is verified.
- **Compacting the desktop's Linux disk file.** Space cleared in Linux is used again there, but goes back to
  Windows' C: only when the file is compacted, which stops everything in WSL.

### The disk keeper (built, 25 December 2026)

`diskkeep.py` in the owner's shared `common` repo (`storage/`, with its own guide), for every project on both
computers: an hourly check of each disk with a warning to the phone (80, 85, 90%, or full within 14 days), and a
daily pass that lists every large folder and clears only copies proven by SHA-256, picture runs a newer run has
replaced, and folders their own project gave an expiry. For TelescopeYoke's data:

- the picture pipeline's frame copies on D: become second names (hard links) for the backup's files, so the
  pipeline finds them where it did and the space is used once;
- `restack.py`'s frame copies on the desktop go three days after they were last used, once proven in the backup;
- older picture runs go after 14 days when a newer run of the same picture has the same stacks.

An only copy is never cleared: it is listed as waiting for the owner.

On 26 December 2026 it cleared Siril's working files from December's benchmark runs (194 GB), after all 500
original exposures behind them were read against the backup's checksums; the stacks and pictures stay. The
desktop's Linux disk: 84 to 66% full.

### Where each kind of data lives

| Data | Made by | Lives | Lifecycle |
|---|---|---|---|
| single frames (tests, focus, looks) | various | laptop, its storage disk after a week | kept; copied to D: by `backup.py` |
| raw frames, session records | `shoot.py` | laptop, then its storage disk (`storage.py`) | kept; copied to D: by `backup.py` |
| calibration masters | `calibrate.py` | laptop `calibration/` | kept; snapshots on D: |
| stacks, finished pictures | `restack.py`, `picture.py` | laptop `frames/*/combined-*`, `web/` | kept; copied to D: by `backup.py` |
| results (photometry, SignalSearch) | `photometry.py` | `~/common/observing/results`, git | kept in git |
| picture working folders | `picture.py` | desktop `~/telescopeyoke-laptop/work` | removed by the run that made them |
| the picture pipeline's frame copies | `picture.py --on` | D: `site-siril/frames` | hard links to the backup's files, made daily |
| restack copies | `restack.py --on desktop` | desktop `remote/data` | dropped after three days, once proven in the backup |
| raw Moon and lucky videos (`.ser`) | `lucky.py`, `moon.py` | laptop, then its storage disk | this copy only: not backed up since 26 December 2026; their stacks and pictures are |
| gear-camera film, mosaics | `gearcam.py`, `mosaic.py` | laptop, its storage disk after three days | kept; copied to D: by `backup.py` |
| caches, research leftovers | various | laptop `cache/` (large files on its storage disk after three days), desktop `freetools/`, `training/`, `dec-lash/`, `igaps/` | kept while there is room (26 December 2026); looked at again if their disk passes 80% |

D: also holds about 1.8 TB that is not TelescopeYoke's; forecasts of D:'s space count it.
