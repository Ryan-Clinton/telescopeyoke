# Readability plan

Status: **all agreed work done, 1 December 2026; Gates 1 and 2 passed (`4e7a50e`, `763a051`), Gate 3 in review. R06 and R07 deferred. A historical record.** Written 1 December 2026 from ChatGPT's
human readability audit of commit `27f2592`. Each of its points below was checked
by reading the repository at that commit. "Decide" marks what the owner settles.

## Verdicts

| # | The audit says | Verdict | What was found |
|---|---|---|---|
| 1 | 1,347 files, 157 in the root, 1,075 in `docs/`, 59 schemas | Right | Counted the same. 137 of the 157 are Python |
| 2 | README too long | Right | 546 lines, 5,824 words. Upgrade steps and the 0.4.1 warning sit in Quick start; the docs table repeats `docs/README.md` |
| 3 | Python too flat; make packages | Right about the look, not agreed as work now | See R06 |
| 4 | Large modules and functions | Right, sizes confirmed | `Mount` 1,251 lines, `shoot.image` 441, `focus.run_motor` 298, `Supervisor` 328. It missed `altair.AltairCamera` (973), the second largest class. Audit 18 point 8 was answered "no refactor" |
| 5 | Research mixed into docs | Partly | 900 files, of which 794 are `darkstar-2026-11` (406 json, 244 logs, 94 csv), already in their own folder. The loose ones are INDI and Siril plans and logs in `docs/` itself |
| 5 | `docs/validation.md` is 16,760 words | Right | It opens on current conclusions; the rest is the dated evidence |
| 6 | `pyproject.toml` mentions CI | Right | Line 9 |
| 6 | `streamlook.py` mentions the tests | Right, and there are more | So do comments or docstrings in 13 other modules, among them `brokers`, `camera`, `altair`, `focus`, `goals`, `host`, `notify`, `patrol`, `schedule` and `simulator`. Some "tests" there mean experiments: read each. Some describe an argument only the tests passed |
| 6 | README's Sun safety line is out of date | **Right, and it is safety text** | It says `goto` "only knows night-sky objects". `mount.refuse_near_sun` has refused named GoTos within 40° of the Sun since 0.4.2 |
| 6 | Research index covers only the Kepler leads | Right | `investigate.py --summary` writes `docs/research/README.md`, so a hand-written index there would be overwritten |
| 6 | CONTRIBUTING says "short modules" | Right | |
| 7 | Rename modules | Not agreed | Same cost as R06 for each file, and `ty shoot` would no longer lead to `shoot.py`. A one-line map (R04) answers it |
| 8 | Too much history in source | Partly | `focus.py`'s opening help quotes a conversation. Many dated comments give the reason for a protection: those stay |
| 9 | Architecture page too thin, under `agents/` | Right | 40 lines; nothing on guiding, jobs, discovery, the stream or safety boundaries |
| 10 | Target layout | Not adopted | See R06. Its `hardware/` for designs would also share a name with `telescopeyoke/hardware/` |
| 11 | What a move can break | Right, and incomplete | Missing: five of the owner's systemd user services name scripts by full path; `remote.py` sends the tracked files to the desktop; 198 lines in 24 root modules hold a quoted `"name.py"`; 49 use `__file__`; 835 of 1,225 imports between modules are inside functions, so a missed one fails only when that line runs, possibly mid-night |
| 11 | The release zip carries the research | Right | Zipped, `docs/research` is 5.6 of 14.7 MB |
| 12 | Agent instructions too long | Partly | 5,907 words in two files. History in them often explains a rule; the owner's rig already has its own file |
| 13 | Scores | No verdict | Opinion |

"No tests" stands: each stage has `ruff check` on changed Python and the checks by
hand named below, nothing more.

## Stages

Each is its own commit or few, and reviewable alone. Order: R00, R04, R01, R02, R03,
R08, R05. R04 comes before R01 so the README has somewhere to send people.

### R00. Safety line in the README
Say that `goto` refuses a named target within 40° of the Sun while it is up, as
`point` does. *Done when* the sentence matches `mount.py`. Files: `README.md`.

### R04. Developer architecture guide
New `docs/architecture.md`, for people; `docs/agents/architecture.md` becomes a
short pointer, so its links hold. Contents: each subsystem and its modules (the
audit's section 3 grouping, **all 137 placed once**, one line each); a command's way
to the hardware; a frame's way to a picture; what is kept on disk and where
(`config.DATA`); the safety boundaries (`policy.py`, `Mount.may_move`, the lock, the
read-only servers); where AI comes in; "to change X, start at Y" for a dozen jobs.
AGENTS.md's layout table stays.
*Done when* every root module is in it and every link resolves. Files: those two,
`docs/README.md`, `CONTRIBUTING.md`, `CLAUDE.md` (its pointer).

### R01. README, about 1,200 words
Keep, in order: what it is, the GIF, what is different, quick start (demo), safety
(whole, never shortened), hardware in brief, what is proven in brief, links,
contributing, licence. Move, word for word where possible:

| From README | To |
|---|---|
| Upgrading, which files to copy, the motion lock | `docs/setup.md` |
| The 0.4.1 warning | stays, one line by the download |
| Full "What it has done" | `docs/results.md`, short version kept |
| Full "What it does" | `docs/features.md` |
| Hardware table | `docs/hardware.md` (AGENTS.md says it is in the README: change it) |
| "What has been proven" | `docs/validation.md` current conclusions, short version kept |
| Roadmap | new `docs/roadmap.md` |
| Person and AI; With an AI agent | `docs/agents/README.md`, a paragraph kept |

*Done when* no fact is lost (each moved paragraph found at its new place), the
download links still satisfy `release.py`'s `disagreements()`, and inbound links to
README headings, from `docs/index.html` and other pages, resolve.

### R02. Documentation navigation
`docs/README.md` gains a short "start here" and a development section. **No published page
moves:** GitHub Pages serves `docs/`, pages are linked from outside (listings, forum
posts, issues) and a Markdown file on GitHub cannot redirect. Plans and specs get one
status line each: built, part built, not built, dropped.
*Done when* every tracked page under `docs/` outside `research/` and `nights/` is in
the index or in a folder the index names.

### R03. Research, evidence, upstream work, audits
- New `docs/research/INDEX.md`, by hand (the generated `README.md` would overwrite
  it): each investigation, its question, answer, dates, main file.
- **Nothing in `docs/research/` or `docs/nights/` moves.** 31 tracked files elsewhere
  cite them by path, `investigate.py` and `agent.py` write or read there, and some
  evidence records its own paths and SHA-256.
- The loose Siril and INDI files: *Decide* between indexing them in place
  (recommended: no link breaks) and moving to `docs/upstream/` with a stub each.
- `telescopeyokeaudits.md`, `WINDOWS-RESULTS.md` and the Altair diagnosis text: move
  to `docs/audits/` and `docs/records/`, fixing every reference. The CHANGELOG cites
  the first. *Decide.*
- `docs/validation.md`: current conclusions stay at the top with the same anchor; the
  dated part is divided by month into `docs/validation/`, only if every inbound
  `validation.md#...` anchor is found first. *Decide*; recommended last.

*Done when* no evidence is deleted and `git grep` finds no old path.

### R08. Stale words
`pyproject.toml`'s CI comment; the wording left over from the tests (an argument that only
the tests used is listed, not removed, as that changes code); "short modules" in
CONTRIBUTING; `focus.py`'s quoted conversation. Comments and docstrings only, except
that argparse prints some docstrings as `--help`: those are kept accurate. A dated
comment explaining a protection is not touched.

### R05. Release contents
`export-ignore` for `docs/research/` in `.gitattributes` would take the zip from 14.7
to about 9 MB. It also takes them from GitHub's own "Download ZIP" of any branch, and
`investigate.py` would start its reports folder afresh in a release. An alternative is
pathspecs in `release.py`'s `git archive`, which leaves GitHub's zip alone
(recommended); its docstring and notes then say the zip is the commit less the
research, which stays at the tag. *Decide.* *Done when* a built zip is listed and
only that is missing.

### R06. Packages: not now
A bulk move has a real cost (verdict 11) and the first sign of a miss could be a
night. Guard and policy recognise scripts by name, so a mistake there weakens or
jams the safety checks. R04's map gives most of the benefit. If wanted later: a
separate plan, reviewed first, beginning with leaf modules (stream first), leaving
each root `name.py` as a thin command, and never `mount.py`, `policy.py`, `config.py`
or `guard.py` in the first pass.

### R07. Large functions: list only
The measured list is in verdict 4. Stays as agreed at audit 18: split a piece out
when its feature needs work, starting with `shoot.image()`, whose blocks CLAUDE.md
guards: any split there states its effect on framing, temperature, minutes and the mount's safety.

## Decided, 1 December 2026 (ChatGPT's review, passed on by the owner)

These change what is above where they differ.

1. Siril and INDI files: indexed in place.
2. `telescopeyokeaudits.md` to `docs/audits/`; `WINDOWS-RESULTS.md` and the Altair
   diagnosis to `docs/records/`, with a pointer left at the old place where needed.
3. `validation.md` left whole.
4. Release zip: leave out bulky experimental evidence only, by pathspecs in
   `release.py`, the Dark Star raw logs first; the research index, main reports and
   links to the full evidence stay in.
5. R06 and R07 deferred.

- R00: both refusals are 40° from the Sun when its calculated altitude is above -1°;
  the destination is checked, not the path.
- R04: a diagram, a table of where to start, one module inventory (`docs/architecture.md`).
- R01: data sources and licence kept; 1,200 words is a target.
- R03 is done when no active reference is broken and no evidence is altered.

Gates, each ending in a push, the commit and a short summary, then a stop for review:
1 after R00, R04, R01; 2 after R02, R03, R08; 3 after R05, with an overall assessment.
