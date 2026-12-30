# Learned bolts: on hold, and how to take it up again

[All docs](../README.md) · [What it is and has shown](bolt-guide.md) · [Outstanding tests](ekos-sky-test.md) · [Roadmap](../roadmap.md#on-hold-learned-bolts)

**On hold since 30 December 2026, the owner's decision:** the move of the night's work to KStars and Ekos comes first
([the order](../roadmap.md#handing-work-to-established-software)). Learned bolts is taken up again when that is complete, its step 5 included. Nothing in it is
dropped, nothing of it has been sent to KStars, and no step of the move needs it.

## What it is for

The owner's own idea, 25 December 2026: a list of known mounts, and for someone who aligns often a program that says "right bolt half a turn, left
bolt half a turn", learns what each did, "and then puts it on a diagram of your mount with the turns and directions". Later that night on the mount:
"the entire point of this is to compare it to bolts".

## Where everything is

All in the private repository `Ryan-Clinton/kstars-bolt-guide` as well as on the laptop.

| What | On the laptop | In the private repository |
|---|---|---|
| The version to send, two commits on KStars `6586dc2` (27 December) | `~/kstars-dev/kstars`, `bolt-guide-only` (`d76f069`) | `bolts-to-send` |
| The version to test: the same on Drift and the two small fixes | `bolts-on-drift` (`0e029e3`), installed in `~/kstars-dev/app-bolts-next` | `bolts-on-drift` |
| The first drawings and their code, taken out on 27 December | tag `before-20261227b/bolt-guide-only` | `bolts-old-diagrams` |
| The owner's own KStars, with this and all the rest | `ours` (`0ef1d43`) | `all-five` |
| The request, the email, the manual's page (its branch: `ekos-bolt-guide`, `6ceba9e`, in `~/kstars-dev/docs`), the printed dials and the program that draws them, the notes, the photograph of a dial, the runs on the mount | `~/ryanclinton.uk/notes/2026-12-26/`, `~/kstars-dev/dials` | `bolts-papers` |
| The commits themselves, as most of the branches above are snapshots: this, Drift, the small fixes, Spoken, True home and `ours`; and the manual's | the branches | `bolts-papers`: `history.bundle` (`git fetch history.bundle bolts-on-drift`, in a clone of KStars) and `manual-history.bundle` |

How it works inside: `kstars/ekos/POLAR-ALIGNMENT-BOLTS.md` in the branch.

## What has been shown

| | Result |
|---|---|
| Its own build on Drift, 28 December (`0e029e3`) | 422 tests in 11 programs, none failed or skipped |
| The version to send alone, 27 December | 393 tests in 11 programs, none failed or skipped |
| Pretend sky, by its own buttons, 28 and 29 December | 1.30° and 1.70° a turn learned where 1.3° and 1.7° were given; aligned in 17 turns, to 2.1' and 1.8' |
| 900 made-up mounts, in its unit tests | all called good; [the figures](bolt-guide.md#what-they-are) |
| The real EQ3, 26 December, an earlier version | up-down learned: 2.02° a turn up, 2.23° down. **Left-right not learned**, a fault since mended |

**Not shown:** the present version on a real mount; left-right bolts learned on any real mount; a pole within 3' by the guide and an outside check; any
mount but this one; the southern hemisphere.

## Still to do, in order

1. **Bring it up to date.** It stands on KStars of 27 December. Drift and the [two small fixes](offering-to-kstars.md#where-each-piece-stands)
   go to KStars before it; put it on whatever they have become by then, build it whole, and run its tests and the pretend-sky runs of A1 and A1b again.
2. **The diagrams, with the owner** (below).
3. **On the mount**: the plan below.
4. **Pictures for the request** (A3): the window with an instruction, and after learning, from the very build offered.
5. **The request's [square brackets]**: those pictures, the link to Drift's request, the pretend-sky run, what the owner did by hand and when, the
   manual's request. Then the email and the request, each on the owner's word.

**Known and left as they are:** the made-up mounts follow the guide's own model, with no stuck bolt, creep or wrong bolt in it. The names of mounts are not
translated. What was learned of the altitude bolts is forgotten more than 5° of latitude away. No thread is given for the EQ3's left-right bolts, as the
sources differ (M6 or M8). An azimuth figure of 1.92° a turn was the owner's own guess by feel, not a published one: it does not come back.

## The diagrams

The owner on the first ones, 25 December: "Really don't like those diagrams but we can circle back to that". **What is wrong with them was
never said**, so it is the first thing to ask, with the old ones on the screen. They are drawn again with the owner, not for them.
There are none in the window now. What is known of what they are to do:

- show *this* mount with its bolts, the one to turn, which way and how far (the owner's idea, above);
- for the left-right bolts, show the same dial as the printed one, 0 to 11: where it stands and where to stop. The owner: dials "could take out a lot of the
  guesswork and make the diagram better". The up-down bolts have none;
- a standard mount from the maker's pictures, not from the owner's: theirs is modified ("there are pictures online");
- say which bolt is which: on the 26th the owner needed help over the chat with that;
- fit the window whole: the old one was cut off at the bottom, and that first window was too small to read and flickered;
- few words. No paragraphs, and no warnings nobody asked for.

## The plan on the mount

Written out in [the outstanding tests](ekos-sky-test.md), marked on hold there; the rows keep their numbers.

| | What | Passes when |
|---|---|---|
| B2 | What the bolts are, for comparing: across each thread, and pivot to where it pushes. Nothing loosened or taken off | written beside what is learned. Not a pass or a fail |
| S4 | Ten minutes hands off, then a minute not tracking, in the bolts' build | its command judges it. In the bolts' build, straight before S3, whatever Drift has shown alone by then |
| S3 | Learn my mount: left-right first, with Dials ticked and the printed dials; up-down with it unticked. Then turns by amount until both are good | both pairs learned, each way; a turn by amount moves the mount by what was said within a quarter; within 3' after tightening |
| S6 | The outside check, `polaralign` at 25° and 20°, bolts not touched | both within 2' of Ekos on each axis |
| S3b | The next night, what it learned used again | no learning asked for; within 3' |
| S3c | Learned a second time, another night | both pairs within a quarter of the first |

The command for S4 and S3 in one go: `KSTARS_APP=~/kstars-dev/app-bolts-next ./ty ekosmount bolts --still 10 --learn --fresh`. A clear night, the
owner at the bolts, about three nights in all.
