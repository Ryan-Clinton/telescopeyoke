# What is kept, for how long, and why

**A strategy for agreement, 28 December 2026. Nothing in it is built, and nothing has been deleted under it.**
How data moves and is copied today is [storage.md](storage.md). This page is about what is worth keeping at all.

## The objective

Run within the disks there are. A disk's room is spent like clear sky: on what needs it most.
Moving and copying decide where data is; nothing yet decides whether it should still exist, so every disk only fills.

## What there is (measured 28 December 2026)

| Data | Laptop and its storage disk | Desktop | Worth |
|---|---:|---:|---|
| Session raw frames, accepted (10,128) | 163 GB | second copy | the science and the pictures: cannot be made again |
| Session raw frames, rejected (2,273) | 38 GB | second copy | 32 GB is cloud; the figures of each are in `frames.jsonl` |
| Session frames with no quality record (271) | 4 GB | second copy | unknown until judged |
| Raw Moon videos (5) | 43 GB | 40 GB of the same | the source of finished pictures |
| Image-processing research (`freetools`, `training`, `igaps`, `cliptest`, `siril-2004`) | | about 230 GB | that work ended on 11 December ("Established solutions first"); its conclusions are written up |
| Dec backlash captures (`dec-lash`) | 0.1 GB | 35 GB on C:, 35 GB on D: | measurements are in the docs; different runs on each disk |
| Hand-moved dump of 21 November | | 70 GB | about 45 GB has a twin in the archive by name and size, still to be proved; **about 24 GB has none: 989 Moon frames and a 5 GB Moon video of 24 October, taken as only copies** |
| Picture pipeline (`site-siril`, `work`) | | 154 GB counted, most of it second names for the backup's files; 28 GB | reproducible from the frames |
| Star catalogues | | 22 GB | in use; can be downloaded again |
| Working files (`cache`, `demo`) | about 21 GB | being copied now | mostly reproducible, not yet assessed |
| Gear-camera film | 5.8 GB | being copied now | some published, some evidence, some rehearsal |

Raw frames came to 205 GB in 31 nights since October, about 80 GB a month, and each is kept twice. One night
(2 November, short exposures of a transit) was 40 GB of it. D: has about 600 GB free and is shared with other projects:
at that rate alone it reaches its 100 GB reserve in about six months. December, at 24 GB, was far lighter, so this is a range
and not a date.

## Each disk on its own

Room freed on one disk is not room on another, so each is forecast and reclaimed by itself.

| Disk | Free | Reserve | At 80 GB a month | What a first pass frees on it |
|---|---:|---:|---|---|
| Laptop, internal | 61 GB | 50 GB | a staging disk: emptied every hour | KStars builds, up to about 10 GB |
| Laptop, storage | about 430 GB | 100 GB | about 4 months: **the first to fill** | cloudy rejects 32 GB, single frames compressed 13 GB, demo and working files 10 to 20 GB |
| Desktop D: | about 570 GB once today's copy is in | 100 GB | about 6 months, and shared | Moon videos 40, Dec captures up to 35, the November dump up to 45, cloudy rejects 32, compression about 13 |
| Desktop Linux disk (on C:) | about 330 GB | 100 GB | not used by the archive | old research about 200, Dec captures up to 35 |

So the 340 to 440 GB is not four to six more months of observing: over half of it is on the desktop's Linux disk, which holds no
archive. On the disks that fill, the first pass buys about one month on the laptop's storage disk and about two on D:. The rest
of the gain has to come from keeping less of each night, and from one copy where two are not earned.

**The forecast** is not one average. Of 40 observing dates the middle one made 3 GB, one in five made over 10 GB, and the largest 37 GB; October and
November made 86 and 96 GB, December 24. So it uses the kind of night planned (a transit in 4 s frames, a patrol, a picture), the
nights usable in that month, both copies, and what is already condemned but still in the holding folder, counted as used until it goes.
It gives a range, and is scored against what the disks did.

## Compression, measured on our own files (28 December 2026)

Lossless only; each sample was read back and matched exactly.

| Files | Now | Compressed | Worth doing |
|---|---|---|---|
| Raw session frames, 205 GB | already lossless (Rice) | 100% | no: nothing left to gain |
| Single frames, 17.7 GB, saved plain | 16-bit | 23% (8 files, 6 to 57%) | **yes: about 13 GB on each disk that holds them**, and save new ones compressed |
| Stacks, finished pictures and mosaics, about 28 GB | 32-bit | 66 to 76% | **not for now**: about 8 GB a copy, against 26 places in the code that would read a packed stack's header as empty (below) |
| Dark masters | 32-bit | 46% (FITS), 35% (zstd) | small, and read every night: left |
| Dec captures, 70 GB | plain arrays | 34 to 42% | yes for the runs that are kept |
| Research arrays (`freetools/stars`) | already packed | 83% | no: a question of keeping, not packing |
| Text logs, 21 MB | | | no: too small to matter |

About 25 to 30 GB across every copy, besides the Dec captures. It helps, and it does not solve it.

**It does not change the forecast.** The 80 GB a month is raw session frames, and those are packed as they are saved (`stacking.save_light`): all 137
of the 14,664 on the laptop whose headers were read, at random, were packed. The 61 to 94% saved on single frames applies to about 7 GB a month, so packing them gives
about 5 GB a month and 13 GB once: one to two weeks more on the laptop's storage disk, not a doubling. Room comes from keeping less.

**What packing does to a file** (one single frame and two stacks; settings `-r` for 16-bit, `-g2 -q 0` for 32-bit. Without `-q 0`, 32-bit packing is lossy):

| Check | Result |
|---|---|
| Pixels, packed and unpacked | the same, bit for bit |
| Keywords, history and comments | all kept. The unpacked file is not byte-identical, so a manifest needs the packed file's own checksum |
| Astropy, pixels | the same, with no change to the code |
| Astropy, header | **`getheader(file)` returns an empty header and no error**: the image is in extension 1. 26 calls do this, among them the filter of a stack in the nova search. This is why stacks stay plain |
| Siril 1.4.5 | opens both; the pixels it saves are the same |
| ASTAP's command line | **does not read them.** Our solver is unaffected: `solve.py` hands it a plain temporary copy |
| Photometry, stacking | unaffected: they read session frames, which have always been in this format |
| Killed part way (three times) | the source is whole, but a broken file is left under the output name; `funpack -t` refuses it |

So a single frame is packed under a temporary name, read back against the original, and only then renamed over it, as `save_light` does. fpack's own
replace-in-place options (`-F`, `-D`) are not used.

## The classes

Each set of data (a session, a run, a video) belongs to one class, by what it is worth and not by its folder or file type. The class decides
copies and life; age alone never does. The same target can fall in two: M31 frames are the nova search's evidence, while a night of a nebula
taken for a picture is class 2, and a session shot to test the camera is class 4.

| Class | What | Copies | Life |
|---|---|---:|---|
| **1 Irreplaceable** | accepted frames of the programmes (M31, M33, Tabby, SignalSearch, transits); anything a published result, a deposit or a candidate rests on; every record, log of a result and photometry | 2 | for good |
| **2 Valuable** | finished stacks, mosaics and pictures; calibration masters that a kept session used; published film and its source | 2 | for good |
| **2b Pictures' frames** | accepted frames of picture targets | 2, then 1 when a disk is short | one copy for good; the second goes first from targets whose picture is finished and not being added to |
| **3 Bulky source** | raw Moon and planet videos; frames of a transit already measured | 1 | video: 90 days after its picture is accepted, then the best frames as a stack only; transit frames: kept |
| **4 Evidence** | gear-camera film, diagnostic captures, test runs | 1 | until its conclusion is written, then 90 days; clips named in a doc or post become class 2 |
| **5 Rejected** | frames the quality check refused | 1 | 30 days, then removed under the rule below; their figures stay |
| **6 Reproducible** | pipeline working files, demo runs, experiment outputs, intermediate stacks | 1 | 14 days after the job that made them succeeds |
| **7 Unassessed** | anything no rule knows | as found | kept, listed, and classed by the agent within a week |

Routine security camera film stays on the camera's own card, which overwrites its oldest. A clip becomes class 4 only when
a session keeps it. Text logs are small (21 MB): compressed after 30 days.

## What must be true before anything goes

1. **Its class says so, and nothing holds it.** A hold is any mention in a doc, a published page, a deposit, a candidate, a
   programme or a queued job. The holds are found by searching for them each time, not from memory.
2. **What it was for is finished**: the stack, picture or measurement exists, opens and is recorded.
3. **What stays is enough**: the figures, the commit and the inputs to make it again, checked present.
4. **A duplicate is proved by SHA-256**, both copies read at the time.
5. **A rejected frame is judged again first**, with the current rules. A fault in that check once refused every frame of a
   clear night (`stacking.judge`), so old verdicts are not proof. Only cloud is removed ("too few stars", "stars down",
   "brightness down"); frames that would not line up, trailed or were deferred stay. A session with nothing accepted
   (16, 5 GB) is looked at before any of it goes.
6. **Two steps.** It goes to a holding folder on the same disk for 14 days, then is removed. Held data still takes its room, and the
   forecast says so. Proved duplicates and reproducible files skip the hold, as there is nothing to regret. With a disk under its
   reserve the oldest held data goes early, after 3 days at least; if that is not enough the owner is told, and no higher class is touched.
   Each removal is a line saying what, why, which rule and what was kept.

## How it runs, in daylight

A subsystem of its own (`lifecycle.py` and its table), beside the mover and the backup and telling them what to do: they carry data, it decides.

- **Assess.** Each morning every set made or changed since the last look gets a record: what made it, for what purpose, whether that purpose is met
  (stacked, measured, published, written up), what holds it, its size on each disk, its class and the day it is judged again. What the program can
  read (the session's plan, its results, mentions) it fills in; **what it cannot, the agent judges and signs with its reason.** A purpose met, or a new use for old
  data, changes the class: the record is judged again when either happens, not only by date.
- **New kinds.** A command that makes files declares their purpose and class. Data with none is class 7: kept, shown, and judged within a week, so
  a new capability cannot fill a disk unseen.
- **Forecast** each disk, as above.
- **Reclaim** when a disk has under 90 days left: classes 6, 5, 4, 3, then the second copies of 2b. Classes 1 and 2 are never touched.
- **Prove what is kept.** The backup already reads a thirtieth of its library each day against its checksums. Added: a sample is opened and used, a frame calibrated and
  a stack loaded, from the archive's copy, each month. A matching checksum says it is unchanged, not that it can be used.
- **Make less.** The night's plan counts gigabytes beside minutes. A run's cloudy frames are judged the next day, while the reason is fresh.
- **Send less.** The daily copy takes every large file, by rule, so class 6 goes to the desktop too: of 104 GB in its library, `demo` is 4 GB and
  `cache` 17 GB, some of it evidence. Once sets have classes, the copy asks the class and leaves class 6 behind.
- **Check the result.** Each reclaim says what it expected to free and what the disk shows afterwards; a difference over a tenth is a fault to look into.
- **Report** one line in the evening's briefing. The owner is asked only when everything allowed has been done and a disk is still short.

## How we will know it works

| Measure | Aim |
|---|---|
| Days left on each disk | over 90, on every disk |
| Data with no class after a week | none |
| Messages asking the owner about room | none in a month |
| Kept per night against made | falls from two full copies: at most 1.6 times what was accepted |
| Forecast a month ahead against what happened | within a quarter |
| Archive samples that open and can be used | all |
| Classes 1 and 2 removed | none, ever: tested by trying to |

Tests run on a made-up archive: a held file, a published one, the last copy, a changed duplicate, a running job's files and an unknown kind must each survive a full
reclaim on an empty disk budget.

Other projects' data on D: and C: is theirs: `diskkeep.py` reports it to them.

## What the first pass could give back

| | About |
|---|---:|
| Image-processing research on the desktop, after its write-ups are checked | 200 GB |
| Second copy of the Moon videos | 40 GB |
| Dec captures on both desktop disks, keeping the runs the docs rest on | 50 to 65 GB |
| The November dump, as far as it is proved to be copies (its 24 October Moon data has no twin and stays) | up to 45 GB |
| Cloudy rejected frames, both copies | up to 64 GB |
| Demo and working files | 10 to 20 GB |
| **Total** | **roughly 340 to 440 GB** |

An estimate from folder sizes, not from proved duplicates. Space cleared in the desktop's Linux disk helps C: only once that
disk's file is compacted, which already holds about 330 GB to give back.

## Reused, and written here (assessed 28 December 2026)

Tried on copies of real frames, on both computers. The rule: storage mechanics come from established tools; what is written here is
only what they cannot know, which is what a set of data is for and whether that is finished.

**What exists already** is 1,454 lines, tests apart: `storage.py`, `planning/disk.py` and `backup.py` here (888) and `diskkeep.py` in common (566). Copying is rsync's
and checking is `sha256sum`'s; the lines are the rules and the order of steps.

| Tool | Licence | Found | Decision |
|---|---|---|---|
| **fpack** (cfitsio) | free, packaged; already on the laptop | Single frames 6 to 39%, stacks 73 to 75% (`-g2 -q 0`; plain `-g` 84 to 85%), all read back the same. `-O` keeps the `.fits` name, so nothing that looks for `*.fits` changes. Raw frames are already in this format | **use it** for single frames, old and new |
| **rmlint** | GPL-3, packaged | Right on one session of the dump (44 duplicates, 0.63 GB). It reports and writes a script, and removes nothing itself. It reads both sides, 32 MB/s on D:, so about 75 minutes for the dump | **use it to report**, where no checksums exist (old research, Dec captures, renamed copies). Where the backup's manifests exist, `diskkeep.py` needs only the one side to find a twin. Removal stays with `diskkeep.py`, which reads both again |
| **rsync, `sha256sum`** | in use | | **keep.** rclone would replace them with the same thing, and gains only if a cloud copy is ever wanted |
| **git-annex** | AGPL-3, packaged | It refused to drop a frame with too few copies, as claimed. But a frame moved to the storage disk **no longer opens at its path** (a dead link; or, unlocked, a small text file in its place), where today's link does. Each disk is its own repository, so every reader would have to fetch first. Adding on D: ran at 13 MB/s, about 6 hours for what is there, and turned frames that the picture pipeline shares read-only | **no.** Its one gain here is the copy count before a removal, which `diskkeep.py` already proves by reading both files. Looked at again if there is a third place for the data |
| **DataLad** | free | git-annex underneath, for sharing versioned datasets | no, for the same reason |
| **iRODS** | BSD-3 | a server and a database that every program must go through | no: for institutions |
| **Robinhood** | free | made for very large (Lustre) file systems, with a database of its own | no |
| **Diskover** | Apache-2 | needs Elasticsearch, a web server and PHP to list folders `diskkeep.py` lists already | no |
| **organize** | MIT | rules by name, age and type, with a simulation. It cannot say whether a stack exists or a doc names the file, except in Python we would write anyway | no |

iRODS, Robinhood, Diskover, DataLad, organize and rclone were judged from their documentation, not run.

**What observatories do.** Rubin's [retention plan](https://rtn-054.lsst.io) keeps raw images at least 100 years in two copies, and derived data at least 10
years with what is needed to make it again. LOFAR [keeps final products for good, intermediate ones about 18 months, and most raw data not at
all](https://www.lofar.eu/wp-content/uploads/2023/06/Data_Management_Capabilities.pdf). They differ because LOFAR's raw data is too large to keep. The classes above follow Rubin for the programmes' frames (class 1)
and LOFAR for bulky sources whose product is finished (classes 3 and 6).

**So what is written** is the table of classes and purposes, the search for holds, the forecast and the holding folder. It calls fpack, rmlint,
rsync and `diskkeep.py`'s proved removal, and has no compressor, duplicate finder or copier of its own.

## Order of building

1. The records and classes for everything that exists now, the forecast for each disk, and a report. It deletes nothing.
2. Compression (fpack) of single frames, old ones by day and new ones as they are saved; the plain copy replaced only once the packed one has been read back the same.
3. The holds, the holding folder and its log, with the tests above.
4. Reclaiming proved duplicates and class 6; then 5; then 4 and 3; then second copies of 2b.
5. The line in the briefing, and the measures.

## Open points

- The Moon videos' finished stacks were not found beside them on either computer in a quick search. Until they are, the videos
  are class 1 and nothing of them goes.
- The README and `docs/features.md` say every raw frame is kept. Class 5 changes that, so they change with it.
- KStars builds (36 GB on the laptop, outside this folder): superseded ones expire once the newer has passed on the kit.
