# The bolt guide and True home, in our own KStars

[All docs](../README.md) · [Results](../results.md#a-bolt-guide-and-true-home-inside-ekos-26-december-2026) · [Validation](../validation.md) · [Calibration](../calibration.md)

A record of 25 and 26 December 2026: two additions to Ekos (the observatory part of KStars), made in a private copy, meant to be
offered to its developers. The spoken numbers were offered on 28 December 2026, on the owner's word ([request 1935](https://invent.kde.org/education/kstars/-/merge_requests/1935)); **the bolt
guide and True home have not been**. The bolt guide is on hold since 30 December, until the night's work has moved to Ekos: [where it stands, and how to take it up](learned-bolts-handover.md). Where every piece stands: [the README's table](../../README.md#kstars-and-indi).

## What they are

**The bolt guide.** Ekos measures a mount's polar error from three pictures and then follows it live, but leaves the person to work
out which bolt to turn. The guide says which bolt, which way and how far.

- A list of known mounts. One is in it so far: the EQ3 family, up-down bolts M8 (a parts shop and an owners' thread say so). For its left-right bolts the sources
  differ, M6 or M8, so no thread is given since the evening of 27 December and the guide compares them with every standard one. Any other mount is learned from nothing
  under "Other mount", with two altitude bolts or one knob (27 December; until then it said nothing to anyone without an EQ3).
- A learning program ("right bolt, half a turn...") that measures what a turn does on this mount, its slack, and each way apart, and
  says which standard bolt that fits.
- It counts turns only from at least two measured turns past the slack in each direction, within 25% of each other, with the other axis moving no more than a
  quarter as much. When it can't, it says why in the window and the module's log and gives only the direction. What was saved before stays saved, but isn't
  counted with while the new turns contradict it (27 December, evening; on the 26th it stopped without a word).
- After a picture without an error it needs two new ones that agree. A turn of a whole turn or more is counted out on the dial ("1 whole turn, from 3
  round to 3"). The altitude bolts' turns are forgotten once the latitude is more than 5° off. How it all works: `kstars/ekos/POLAR-ALIGNMENT-BOLTS.md` in the branch.
- Never more than two turns asked for at once. Two mounts of a kind kept apart by a name of their own; what was learned can be forgotten.
- A pair is kept as soon as it is learned. Learning that is stopped half way, by the button, by closing the window or by a new alignment, drops the pair in hand and leaves what was known of it, and the error is measured anew. Before that, stopping it after
  a bolt had been turned gave the next instruction for the old error.
- When the turns do not fit the chosen mount, a checklist, with a ruler as the last resort.
- A window of its own in large words, with buttons for which bolts come first.
- "Hands free", for someone who cannot reach the button: a turn is taken as made once the error has moved and stayed still.
- Printed dials for the left-right bolts. The up-down bolts have none.
- A picture lost to cloud is taken again and the others kept, where Ekos gives up and starts again.

**How sure is it?** One test learns and then aligns 300 made-up mounts, the same ones each time (0.4° to 4° a turn, slack up to 0.35 turn, a hand up
to 0.06 turn off): the guide called all of them good, 289 or more of each 300 really within 3' and the rest within 3.9' (it goes by what it measures), a median of 5 turns after learning, 30 at most, no rate more than 11% off. With a tripod that gives (the other axis moving
along by 30 to 60%) nothing was learned, as it should be, and all were still aligned by direction. The made-up mounts follow the guide's own model, so this proves the arithmetic, not a real mount. It has no stuck bolts, creep or wrong bolt in it.

**True home.** One button. It finds by plate solves where the mount's home really is, drives there, makes that place home, and checks it.
No marks on the mount. The driver has to accept "this is home", which needed a small change to INDI's EQMod.

**Is it new?** A search on 25 December found each part somewhere and nobody with them together. COAA PolarAlign has a mount list and
gives turns from the screw thread, not live. OpenAstro Ara notices when a bolt works backwards. NINA's plugin learns, but for motorised
adjusters. It was a web and source search, so something may have been missed. Taking three pictures and following them live is Ekos's own work.

## How a turn is matched to a bolt

A bolt moves the mount by its thread's pitch at a distance from the pivot: distance = pitch / tan(degrees a turn). The turn alone cannot
name the bolt, as a coarser thread further out gives the same angle. The guide says at what distance each standard bolt would fit, or only
the one whose thread the list gives (since 27 December); a ruler settles it. Pitches used: M5 0.8, M6 1.0, M8 1.25, M10 1.5 mm, 1/4-20 1.27, 3/8-16 1.5875.

Until the evening of 26 December the list had 1.92° a turn for the EQ3's left-right bolts, and the agent called it published. It was the
owner's own turns by feel on 1 November, before the dials. It was taken out: the list has threads only, and a rate is learned.

## What has been tested

| What | Pretend mount | Real mount, 26 December 2026 |
|---|---|---|
| Learning the up-down bolts | yes | **Worked**: 2.02° a turn up, 2.23° down, by hand with no dials. An M8 pushing about 35 mm from the pivot would do that; not measured with a ruler |
| Learning the left-right bolts | yes | **Not learned, by a fault in the guide**: see below |
| Turns by amount | yes | Partly: followed for the large up-down error, not to the end |
| Spoken numbers | yes | **Worked**, two rounds, with some help over the chat about which bolt: to 0.6' and 0.1', then about 2' on both, by the guide's own reading |
| The same, by `polaralign` | not compared | 6.3' and 5.7' after the first round; 4.5' and 3.9' after the second. **Under 3' has not been shown** |
| Waiting out a cloud | yes, 70 s | Pictures lost to cloud while following the bolts were waited for. One lost among the first three: not met since the change |
| True home | yes, 0.00° left | **Worked once**: 0.61° out in RA, 0.01° in Dec before; 0.01° and 0.01° after; 0.03° and 0.01° by `findhome`. Since then rewritten, and passed four runs of four on 29 and 31 December ([where it stands](true-home.md)) |
| The mount's own creep told apart from a bolt | in KStars's unit test, both hemispheres | Not tried; the fault itself is in that night's log ("Creep" below) |

True home's check looks again in four of the eight directions it measured, so it shows that home was set where the measurement put it; it is not
an independent measurement. That came minutes later: `./ty mount findhome`, our separate measurement, eight places from 19:44, found home out by
+0.03° in RA and -0.01° in Dec (±0.03° each). With home right, each direction still read 0.4 to 0.5° in hour angle, opposite ways on the two sides of the pier. That part
is not home, and setting home cannot remove it.

## Why the two polar measurements disagreed

After the first round the guide said 0.2' and 0.6', and `polaralign` about 11' west and 2' high.

- **Creep.** Ekos puts every movement after the third picture down to the bolts. With nobody believed to be touching them its left-right figure crept
  0.18' a minute east; it had been live for 38 minutes, so up to 7' of the gap.
- **Creep at its worst: a mount standing still.** Found in the 18:13 run's log on 27 December: for the first 45 or so live pictures the tube did not
  move in the sky while RA ran on by 0.48°, and the guide's figures went from -12.0', -0.5' to +34.4', -27.5' with no bolt turned. Working out what Ekos
  shows for a still tube gives -11.8', -0.6' to +32.3', -27.3'. That fits slack in the RA gears being taken up after the last slew, which ended the other way
  from tracking; the slack itself was not measured. The bolts being learned then were judged by those figures.
- **A short turn.** All that night's guide runs used 20° between pictures, 40° in all (the command's own setting is 30°; the agent chose 20°).
  By calculation a quarter of an arcminute of tube shift at one picture then moves the left-right answer 3 to 5'. A fresh measurement by
  the guide at 19:20 still differed from ours by about 6½' left-right and 3½' up-down, which a third of an arcminute at the middle picture would explain. **That is a fit to the figures, not a proof.**
- It is not the arithmetic: both programs' sums on the guide's own three pictures agree to 0.1' left-right and 0.7' up-down, the
  0.7' being the air's bending of light.

**The voice and the bolt guide are separate changes** (the owner, 27 December 2026: "seperation"); neither needs the other. The guide's own
"Spoken" box is gone from it. **Five pieces, each apart** (the owner, the same day: "5 distinct things"). Branches in `~/kstars-dev/kstars`, each a snapshot in the private
review repository under the second name: `paa-spoken-error` / `voice`, `true-home` / `true-home`, `paa-drift` / `drift`,
`bolt-guide-only` / `bolts`; the fifth is the driver's "set home", `~/kstars-dev/eqmod-patch/eqmod-1.8-set-home.patch`. `ours` / `all-five` has
the four together and is what `./ty ekosmount` runs. `bolts-on-drift` is the bolts on top of Drift, as they would stand in KStars: their tests
on the mount run in it (`~/kstars-dev/app-bolts-next`). Each builds and passes its tests alone. None is with KStars or INDI yet.

**The voice goes to KStars first**: a "Speak" box beside Refresh. Branch `paa-spoken-error` in `~/kstars-dev/kstars` (a snapshot of it is `voice` in the private review repository), installed apart in `~/kstars-dev/app-voice`
(`KSTARS_APP=~/kstars-dev/app-voice ./ty boltsim --spoken`). Going by the voice alone the pretend mount went from 42' and 24' out to 1.8' and
1.2' in 8 turns. A list beside the box chooses the voice (the owner: "we should probably let people choose"): every installed voice of the
computer's language, eSpeak's nine plain accents before their 936 speakers, a sample when one is picked, kept after a restart
(`./ty boltsim --voice NAME`; `--window` to try them by hand). Left alone, Qt takes the first listed, on the owner's laptop
"English (Caribbean)". If the end of a sentence is never reported (the sound failed) it speaks again after ten seconds. The Focus tab speaks too (the owner,
the same day: "very usefull when the focus is very far out or when focusing the guidescope"): "Speak" there says the stars' HFR after every framing picture,
with any camera and no focuser needed. Ekos's own star finding loses a ring from about 40 pixels across, or calls it a small star, so with fewer than ten
stars found the brightest ring is measured as `focus.py` does (`ringsize.cpp`): right on made-up rings 20 to 320 pixels across, quiet on empty skies.
Since the evening of 27 December: discs with no hole (a refractor's) and with one of up to 55% read within 15% from 24 to 240 pixels across; strips
of cloud are refused, a round even patch of cloud still is not. It says nothing while a motorized corrector turns the mount, stops when it is unticked or the
work is stopped, reports a voice that fails in the module's log, and keeps one voice for every optical train. `testvoice` runs all that on Qt's mock engine.
A voice that failed costs no more star detection, and is tried again every half minute; Focus and Align never speak at once; without speech in the
build the box stays off (tested in such a build). Only the light joined to the brightest star is measured: with two wide rings near each other it said
"no stars" before. In KStars's Flatpak the box is disabled: KDE's runtime has no speech engine but Qt's silent one (ours adds speech-dispatcher's library).

**What goes with it when it is offered** (checked against KStars's own rules, kept as a list in [offering-to-kstars.md](offering-to-kstars.md), 27 December 2026): two commits, one a feature; the words as
whole translatable phrases; the ring measured off the screen's thread (0.12 s on 20 megapixels, 0.4 s on 61, i7-7700HQ); Qt's speech named in the README and the Debian list; two passages for
their online manual (branch `ekos-speak` in `~/kstars-dev/docs`, a clone of `kstars-docs-kde-org`); the email and the merge request
(`~/ryanclinton.uk/notes/2026-12-26/kstars-voice-draft.md`, `kstars-voice-merge-request.md`). Still to do before a merge request: pictures of both boxes, and
the owner hearing the voice as mended since (B1 there), as their rules want it tested by its author first. The style check is `~/kstars-dev/astyle-env`. The other four have had it since.
On about 150 real pictures in focus some bright stars with haloes read as rings; Ekos finds many stars in such pictures, and then its own figure is said.
An earlier line here said that no real picture from far out was kept: wrong. The single pictures in `frames/` hold 42 of a star out of
focus, 56 to 364 px across, from 13 dates (6 October to 26 December). The measure is within 15% of a second method on 38, steadily about 11% low, worst 21%; six pictures of
cloud, glow or daylight read as stars. The table and eight crops are in the private review repository, branch `voice-papers`. `./ty boltsim --focus`: 19, 10, 4.3, 2.5, 1.5 coming in, 2.5 past it; since then it points at a bright star first, as where
the pretend mount pointed by chance there was none bright enough far out ("no stars", 27 December). This branch was used on the real mount on 28 December, for polar alignment and for focus ([the outstanding tests](ekos-sky-test.md), "Passed already"). One build tree serves every branch: `git switch` and build
before `./ty kstarsdev install`. Nothing is sent without the owner's word.

**What others report** (searched 27 December 2026; forum posts, so reports and not measurements of ours):
- Ekos against PHD2: [1 to 2' apart](https://forum.indilib.org/forum/ekos/10056-inconsistent-polar-alignment-results.html) (2021), and in the same
  thread one mount whose repeat runs disagreed, put down to the mount not being steady. Hy Murveit, who wrote the present routine, [does not believe its numbers
  much under 1'](https://forum.indilib.org/forum/general/8602-new-polar-alignment-scheme-and-features.html), or half that (2021).
- Creep: in that second thread a user warned that a badly tracking mount shifts the star "without you doing anything". NINA's three-point plugin had it too:
  its [version 2.2.9.0](https://github.com/isbeorn/nina.plugin.polaralignment/blob/master/PolarAlignment/Changelog.md) models the tracking, so time spent
  adjusting no longer drifts the reading. Read on 27 December: it takes perfect tracking as given and uses only the picture's centre, which Ekos did
  already. Neither can tell a mount that isn't tracking from a bolt; ours can, by the picture's rotation.
- Tube shift, called flexure: blamed for changing answers in Ekos and PHD2 threads. No one found who puts a figure on it for a short turn.
- Nobody found reporting a gap as big as our 11' put down to Ekos's sums, on current versions. The old fault that doubled the error
  ([bug 434171](https://bugs.kde.org/show_bug.cgi?id=434171), 2021) is marked fixed.

## Faults the real mount found

| Fault | Now |
|---|---|
| The live reading takes the mount's own movement in RA for a bolt turn | The picture's rotation separates the two. Passes its test. Practice run of 27 December, once the pretend pictures turned as real ones do: bolts learned exactly, lined up within 1', but 9' and 12' then read as 6.8' and 11' (8.2' and 12' before this fix), with about 2' of movement in RA that was not there. The camera angle was taken from two found stars, too coarse for it; with the plate solver's own angle they read 8.1' and 12' (27 December). The 0.9' left is not explained. Not tried on the sky |
| Turns that ended going east left the gears' slack to come out after the picture | Our moves, and True home's, end going west |
| True home's first run refused to set home for that reason (19:10) | It passed at 19:37 |
| Left-right learning ended with nothing. Half turns west 14', 48', 43', back east 21', 25', 48'; the first each way takes up slack, so east was judged on 25' and 48', which disagreed, and it stopped there without a word | It asks for another half turn, up to five each way, and leaves out one that did less when the rest agree closely (27 December, `38e5b28`). Given these turns and one more like the last, it learns 1.5 to 1.6° a turn. Not tried on the mount |
| "D" sounds like "E", and "W" ends in "U" | It says up, down, east, west, with a pause before the number |
| The first window was too small to read and flickered | Its own window, full size |
| One lost picture ended the measurement | It is waited for |
| An open practice KStars stopped the real focus, and the camera warmed to 4.7 °C | A practice run no longer blocks it; a part-cooled camera is handed over as it is (not yet met for real) |
| Start of the guide to the first spoken number: 2 min 22 s | 45 s of it, a watch over the cooler, now runs beside KStars starting. Not timed yet |
| Each new start wiped the last run's KStars log | The last ten are kept |

The tube was also sent home on a rain estimate while the owner was turning a bolt. Rain is a warning only, now
([owner-rig](../agents/owner-rig.md)).

## Running it

    ./ty indimount serve            EQMod, first (our build: config.toml, [mount] eqmod_driver)
    ./ty ekosmount bolts --learn    the learning program, then turns by amount
    ./ty ekosmount bolts            straight to the numbers; `ekosmount voice` and `quiet` for the speech
    ./ty ekosmount home             True home; --measure stops once measured; --window by its own button; --put-out RA DEC first sets home wrong on purpose
    ./ty ekosmount bolts --sim      any of them on a pretend mount (`home --sim`; `bolts --sim --cloud 70`)

Leave `--step` alone: shorter turns measure worse. `./ty kstarsdev` builds, installs and tests the copy of KStars in `~/kstars-dev`.

## Where the code is

- KStars: the branches above in `~/kstars-dev/kstars`, copied to a private repository for review with a note for the reviewer,
  the EQMod changes and the dial sheet.
- The outside reviews to 27 December are applied. The next is owed once the full builds have passed.
- Here: `ekosmount.py` (the real mount), `boltsim.py` and `ekosmount.py --sim` (pretend ones), `ekospolar.py` (the link to Ekos), `kstarsdev.py`.

**True home, Drift and Spoken after the bolt guide's faults (27 December 2026, evening).** True home: a slew or solve that never ends stops it after
10 minutes with the mount stopped; interrupted during the check it says home is set, not "as it was"; it gives a margin with its answer. On 1000 made-up mounts
the answer was at worst 0.12° off with good solves (946 found, the rest refused), 0.31° with slack left in the gears, and with one wrong solve 973 were refused
and none was more than 0.11° off. Drift: 300 made-up setups over the whole sky above 20°, scatter like our camera's in every picture, median 0.3' and worst 1.3' wrong, against 17' and 419' without it.
Drift keeps to one way of calculating for a whole refresh: a picture whose rotation can't be used gives no figure, where it used to go back to the
centre alone without a word, and a motorized corrector or the bolts' learning could have acted on that. The correction triangle moves with the mount
(it had gone on pointing where the numbers no longer did). It also allows for tracking around the misaligned axis, as the
numbers do. An automatic correction by a motorised base goes by the picture's centre alone, as KStars
has it (28 December): INDI's simulated pictures don't turn with the polar error, so by the rotation it never settled there, and KStars's own
`testAutoCorrection` would fail. Its timeout, which KStars doesn't check after a failed solve, is a commit of its own (`paa-correction-timeout`). Testing the triangle in both hemispheres found a fault KStars has
today: at southern sites its altitude leg points the wrong way, and following it doubles the altitude error. That is a commit of its own under Drift (branch
`paa-south-triangle`, `south-triangle` in the review repository), to be offered before it. The solver's rotation is in KStars's log now, so a night's pictures can be worked through again
with and without the fix; the pictures of 26 December, which have none, are a test with a still tube's rotation put in.
Spoken: nothing wrong in it; our own runs were. The sealed run reached no speech service, so `./ty boltsim --focus` had passed on words only written in the
log. It now starts a silent service of its own, waits until the focuser has arrived, and `keep_picture` makes its setting in the Focus tab, which had undone it.

**Spoken, its speech service stopped and started (27 December 2026, 22:00).** `./ty boltsim --focus` now does it at the end, and the first time found
a fault: KStars found the service again and stayed silent. Qt's Speech Dispatcher engine, deleted after a failure, connects once more
and fails again, and Ekos took that for the new engine's failure: up to a minute silent, not the half we had written. Mended in `voice.cpp`; its test in
`testvoice` fails without it. The run on the mended build is in the queue.

**True home's steps, tested (27 December 2026, night).** Until then only its sums had a test, not the steps that move the mount. They are now in a class
without a window or INDI, run against a pretend mount for each way they can fail, with each safeguard taken out in turn to see a test fail. It
found one fault nobody had seen: with home several degrees out, the correction from the first places could have the next one reached turning
east, which lets the gears' slack back in. New: it waits for each answer of the driver and reads the result back; the park position is put back after the
mount has stopped, and it says so if it could not be; it gives way to the guider, the Scheduler, captures and the other alignment tools; it runs only with the Sun
6° below the horizon; closing its window stops it; "Done" is said only of a home that was checked; and it has "Measure only". On
mounts made of solid parts, turned by matrices and not by the fit's own sums, home is found to 0.06°. This version has not yet run whole
in KStars, on the simulators or on the real mount; what has passed and what is owed is A2 and S7 of [the outstanding tests](ekos-sky-test.md).

**True home by its own window, and home put out on purpose (27 December 2026, late).** Until then every pretend run was started by a command only `ours`
has, so the branch offered to KStars had never been run from end to end. `./ty ekosmount home --sim --window` presses its own buttons on a display
nobody sees and keeps the pictures. `--put-out RA DEC` sets home wrong by a known amount first, by the motor counts, and the run passes only if
that is what it finds. `./ty mount jog`, which the plan had named for it, refuses an RA or a one-way step at home. Found on the way: a `findhome` broken off before home
was set could have had its places used again after it, as EQMod counts home the same wherever it is set; they are now dropped with the old home's
other figures.

The tests still owed, those that need stars apart from those that don't: [outstanding tests](ekos-sky-test.md). What is still to do is in [the owner's jobs](../agents/owner-jobs.md#the-bolt-guide-and-true-home-from-26-december-2026).
