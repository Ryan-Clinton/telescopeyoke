# Dark Star in crowded fields: a plan to find the cause and fix it

Status: **a plan, nothing run, nothing sent.** 29 November 2026. Case 1 of
`docs/helping-the-community.md`, split out. The rules there apply to all of this: it runs on
copies, apart from the production pipeline; development and held-out data stay apart, and the
held-out data is used once; failed results are kept; nothing goes to the suite's author or its
repository without the owner's go.

## What was measured

Seti Astro Suite Pro 1.24.8's Dark Star (the AI4 mono model), run by `freetools.remove_stars`
on 53 channel stacks from 17 collections (`docs/free-tools-plan.md`,
`docs/research/free-tools-2026-11-23/`):

- a planted faint line kept in all 53 stacks (median 100%);
- a typical star left with 0.2% of its brightness (our old code left 1.1%);
- but on crowded fields with bright nebula behind the stars (the Tarantula, M42, NGC 7822),
  Dark Star's **own output, before our blend**, leaves the stars. On one Tarantula stack it
  removed almost nothing. 46 of 53 passed for the hardest tenth of the stars.

Not to be confused with M101, where Dark Star removes the stars and our blend puts a share
back: that is ours, fixed in `freetools.py`, and outside this plan.

## What Dark Star's code does (read 29 November 2026)

From `src/setiastro/saspro/cosmicclarity_engines/darkstar_engine.py` and `cli.py` on the
suite's public repository (`setiastro/setiastrosuitepro`, GPL-3.0, main branch as of that
day; releases have moved from 1.24.8 to **V2.1.1**, so these lines are today's code, not
necessarily the code that was measured):

| Step | What it does | Why it could matter on a crowded, bright field |
|---|---|---|
| Stretch, decided for the whole image | Stretches (a midtones transfer to a median of 0.25) **only when the image's median above its minimum is under 0.125**; otherwise runs on the image as given | Bright nebula raises the median. A Tarantula or M42 stack may cross 0.125 and skip the stretch the others get, so the model sees a different kind of input |
| Our stretch first | `freetools` gives it our asinh stretch (sky at 3 sigma, top 0.01% clipped); Dark Star may then stretch again | Two stretches on most fields, one on bright ones: the inputs differ by field |
| Unstretch | Inverts its stretch using the **output's** median, not the input's | Removing many stars from a crowded field changes the median, so the inverse may not match the forward |
| Tiles | 512 px tiles (or smaller, capped by the device), overlap 0.125 of a tile, soft-blended; 64 px reflect padding at the edges | A tile full of bright nebula and stars has no plain sky to anchor on |
| Precision | On an NVIDIA card of compute capability 8.0 or newer the model runs in half precision (autocast); we ran with `--gpu` | Bright stars over bright nebula sit near 1.0, where half precision is coarsest |
| Mono model | One mono plane copied into three channels, through the mono-trained network | As intended for our mono stacks |
| Mode | `unscreen` (default) or `additive`; `--processing-path` and `--compatibility-mode` too | A different extraction may behave differently near 1.0 |
| Command line | `darkstar` takes `--chunk-size`, `--overlap-frac`, the mode, the processing path, edge padding and `--gpu/--no-gpu` | All the settings below can be changed without touching its code |

These are leads from reading the code, not findings. Each is tested below.

## The data

- **Development:** the failing stacks already measured (the Tarantula, M42, NGC 7822), and
  two fields that passed, as controls: one bright-nebula field that passed and one plain field.
- **Held out, chosen before any work starts:** crowded fields with bright nebula that have
  not been through Dark Star yet, from our own frames and from data we may use (contributors'
  data only with permission, and their pictures never redistributed). If fewer than three such
  fields exist, that is said, not filled with fields that were used.
- **Measures:** the two rules already used: the planted faint line kept (within 5 points of our
  own code), and the stars' brightness left (typical star, and the hardest tenth). Plus the
  plain question of whether the output is finite and the tile seams invisible.

## The experiments, in order

Each step is run on the development fields only, and each result, pass or fail, is written
into this plan's results file.

0. **Today's version.** Run V2.1.1 on the failing fields as they were run before. If it no
   longer fails, the fault was fixed upstream: record that, and the plan ends there (apart
   from checking the held-out fields once).
1. **What the model was given.** For each field, record the median that decides the stretch
   (above or below 0.125), whether it stretched, and the input's range. If the failures are
   the fields that skipped the stretch, that is the first cause to test.
2. **The stretch.** Give Dark Star the linear stack (no stretch of ours) and, separately, a
   stack stretched to a median of 0.25 by us, so every field gets the same kind of input.
3. **The unstretch.** Compare what comes back with the forward stretch undone exactly (from the
   input's own figures) against the suite's inverse from the output's median.
4. **Precision.** The same field on the GPU and with `--no-gpu` (full precision on the CPU).
   If only the GPU fails, half precision is the cause.
5. **Tiles.** Chunk sizes 256, 512 and 1024 where the memory allows, and overlap fractions
   0.125, 0.25 and 0.5.
6. **Mode and path.** `unscreen` against `additive`; edge padding off and on.
7. **The model.** Only if none of the above changes the result: crop small regions of the
   failing fields, prepared exactly as the model expects (the stretch, a median of 0.25,
   full precision, one tile), and see whether the stars are still left in its output. If they
   are, the model itself is the cause, and that is the conclusion; not before.

## What we would give back

- **A fix in the code around the model** (a step 1 to 6 cause): written in the suite's own
  Python on a fork, checked once on the held-out fields, and offered as a pull request with the
  before-and-after scores and pictures of our own fields. The suite accepts outside pull
  requests (several were merged in November 2026). First: read its licence (GPL-3.0) and its
  publishing notes (`PUBLISHING.md`; it has no contribution guide), and search its issues and
  pull requests for the same fault. On 29 November 2026 no issue mentioned Dark Star leaving
  stars.
- **A settings change only** (for example, CPU or a larger overlap): the figures and the
  setting, offered to the author as advice, and the same setting used in `freetools.py` once
  measured there.
- **The model** (step 7): retraining is the author's work. We give a reproducible case, our
  figures and our scoring code (the planted lines and star residue), which is useful in itself.

Our own `freetools.py` changes only after this, and then through the usual measured route,
not as part of this plan.

## What it needs

The desktop's GPU, where the research ran Dark Star (it did not answer on 29 November 2026, so the install is not checked), the stacks already kept for
the research, and no clear sky. Each step is a few minutes per field; steps 0 to 6 together
are a few hours.
