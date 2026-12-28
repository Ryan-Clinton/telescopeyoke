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
| Hand-moved dump of 21 November | | 70 GB | frames and videos, probably copies of the above: to be proved |
| Picture pipeline (`site-siril`, `work`) | | 154 GB counted, most of it second names for the backup's files; 28 GB | reproducible from the frames |
| Star catalogues | | 22 GB | in use; can be downloaded again |
| Working files (`cache`, `demo`) | about 21 GB | being copied now | mostly reproducible, not yet assessed |
| Gear-camera film | 5.8 GB | being copied now | some published, some evidence, some rehearsal |

Raw frames came to 205 GB in 31 nights since October, about 80 GB a month, and each is kept twice. One night
(2 November, short exposures of a transit) was 40 GB of it. D: has about 600 GB free and is shared with other projects:
at that rate alone it reaches its 100 GB reserve in about six months. December, at 24 GB, was far lighter, so this is a range
and not a date.

## The classes

Each kind of data belongs to one class. The class decides copies and life; age alone never does.

| Class | What | Copies | Life |
|---|---|---:|---|
| **1 Irreplaceable** | accepted frames of the programmes (M31, M33, Tabby, SignalSearch, transits); anything a published result, a deposit or a candidate rests on; every record, log of a result and photometry | 2 | for good |
| **2 Valuable** | accepted frames of picture targets; finished stacks, mosaics and pictures; calibration masters that a kept session used; published film and its source | 2 | for good, looked at again only if a disk is short |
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
6. **Two steps.** It goes to a holding folder on the same disk for 14 days, then is removed. Each removal is a line saying
   what, why, which rule and what was kept.

## How it runs, in daylight

- **Assess**: each morning, what was made since yesterday is classed. The command that makes a new kind of data declares its
  class; without one it is class 7 and shows up.
- **Forecast**: for each disk, the days left at the last 30 days' rate, and what tonight's plan will need.
- **Reclaim**: when a disk has under 90 days left, the cheapest class first: 6, 5, 4, 3. Classes 1 and 2 are never touched.
- **Report**: one line in the evening's briefing. The owner is asked only when classes 3 to 6 are spent and it is still short.
- **Make less**: the plan counts a run's gigabytes beside its minutes; short-exposure transits are the largest cost.

Other projects' data on D: and C: is theirs: `diskkeep.py` reports it to them.

## What the first pass could give back

| | About |
|---|---:|
| Image-processing research on the desktop, after its write-ups are checked | 200 GB |
| Second copy of the Moon videos | 40 GB |
| Dec captures on both desktop disks, keeping the runs the docs rest on | 50 to 65 GB |
| The November dump, as far as it is proved to be copies | up to 57 GB |
| Cloudy rejected frames, both copies | up to 64 GB |
| Demo and working files | 10 to 20 GB |
| **Total** | **roughly 350 to 450 GB** |

An estimate from folder sizes, not from proved duplicates. Space cleared in the desktop's Linux disk helps C: only once that
disk's file is compacted, which already holds about 330 GB to give back.

## Order of building

1. The classes as one table in code, with every present folder in it, and a report that deletes nothing.
2. The holds, and the holding folder with its log.
3. Reclaiming classes 6 and proved duplicates; then 5; then 4 and 3.
4. The forecast, and the line in the briefing.

## Open points

- The Moon videos' finished stacks were not found beside them on either computer in a quick search. Until they are, the videos
  are class 1 and nothing of them goes.
- The README and `docs/features.md` say every raw frame is kept. Class 5 changes that, so they change with it.
- KStars builds (36 GB on the laptop, outside this folder): superseded ones expire once the newer has passed on the kit.
