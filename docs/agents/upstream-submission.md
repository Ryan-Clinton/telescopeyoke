# From a fault to something ready to send upstream

For `upstream-submitter`, `submission-reviewer` and the main session that starts them. Status: built 1 January 2027; what it has been tried
on is at the end.

    a finding (bug hunter, a session, the owner) -> upstream-submitter -> submission-reviewer -> the owner's go -> ./ty offer send

It adds no gate and no ledger. What an offer must have is [offering-upstream.md](../development/offering-upstream.md); what each project
wants besides is [offering-to-indi.md](../development/offering-to-indi.md) and [offering-to-kstars.md](../development/offering-to-kstars.md);
the record is `./ty offer`. This page is how the work is done before them, and when it stops.

## The main session's part

Start `upstream-submitter` with: the fault in a few sentences, where it was seen, the project if known, any branch or ledger number (B13),
and `triage` if only the first two stages are wanted. Nothing about what you think the answer is.

It can't drive the kit, start a `./ty bg` job, say the owner's go, send, or change this project: what it needs of those is in its report, and
the main session does it and resumes the same agent (`SendMessage`). A whole KStars build and its full suite are such jobs. When it ends
without a verdict, out of turns, resume it: unfinished is not a no. It leaves everything in `cache/upstream-hunt/NAME/package/`:
copy that folder to `cache/offers/packages/NAME/` (the private ledger's repository on the owner's computer), commit it there, and put to the owner the
verdict, and only what needs them.

After sending: `./ty offer outcome`, and what a maintainer asks goes back to the same agent or a fresh one with the package's folder. The
answer to them goes out on the owner's go. Ready work is opened again for a concrete fault, a changed rule, overlapping work of theirs or a
maintainer's comment, and for nothing else.

## 1. Is it worth sending?

- **The owner's own word first.** `cache/bug-ledger`, `./ty offer list` and the project's page say if it is on hold, parked, declined or in
  another session's hands. On hold is an answer: stop there.
- **A security matter** (a stranger on the network, a device's reply or a file could take control) goes no further in this procedure: say
  PRIVATE, in the answer and not in any file, and stop. Their `SECURITY.md` has the way.
- **Is it theirs?** Would someone who has never heard of TelescopeYoke meet it, doing something ordinary? If it needs our software, our
  policy or our rig's odd settings, it stays here.
- **Is it real?** The lines, the steps that reach it, and the fault seen on their newest code without any change of ours. Not reproduced is
  said so: it may be worth a report, never a fix.
- **Has anyone asked?** A report, a forum thread, a comment. Demand is support; no demand is nothing against a fault that reproduces. For a
  new feature it matters much more: a feature nobody asked for is asked about first.
- **The right form**: a fix, a bug report, a question to the maintainers, or a private report. A fix on a device we have not got is
  often better as a report with the evidence. So is a change to what a standard property means.

## 2. Is the road clear?

    ./ty upstream search PROJECT "symptom" "name in the code" "the other word for it" --file PATH --keep FILE

At least three terms: what a user would call it, what the code calls it, and another word for the same. Then:

- open every request, issue or commit that could be the same, and read its diff, not its title. Mended in part is the commonest answer;
- the projects beneath are searched with it (for a driver, INDI's core), merged and unreleased work above all. On 29 December 2026 a fix of
  ours was finished before anyone saw that INDI's core had it already;
- a maintainer's own branches are listed: one that names the same thing is read;
- their forum and the web, by symptom (INDI's forum is where its users report);
- a place that could not be read is unknown, and is said. `NOT READ` is never "nothing found".

It is done again before the fix is begun and again at the end. An open request that is stale, or covers part, is not a closed road: say what
is left, and whether to offer it to its author first.

## 3. Their rules, today

`./ty upstream rules PROJECT --keep DIR` fetches them and shows what changed since they were last read. Read them whole. Make
`compliance.md`: every requirement they publish, one to a row, with its source (address and revision), PASS, FAIL, NOT APPLICABLE or
UNVERIFIED, and the evidence. UNVERIFIED is the answer for anything not checked. What a maintainer likes, seen in past reviews, goes in a
table of its own headed "practice", never among the rules.

Where their rules and our page differ, theirs win, and the difference is in the report so that the page can be put right.

## 4. The work

The first line is written to their rules. The change is the smallest that mends the cause, on their newest master, in a clone of its own.

Then **the bar above theirs**. This list is what their maintainers have been seen to do to a request themselves (INDI's 2583, 2591, 2594,
2595, 2597, 2603 and indi-3rdparty's 1449; KStars's !1873, !1949), so what passes it holds few surprises. It is complete: nothing is added to it for one
submission.

1. Merged with their newest master, and built with no warning there. A driver is built on INDI's core master as well.
2. Each new test fails on their code without the change, and with each safeguard taken out on its own.
3. Each new test run ten times over: a test that fails now and then is a fault of ours.
4. For a driver, one ordinary session through the old code and the new on a fake device, everything sent compared: the only differences are
   the ones meant.
5. Every new write or wait, followed through refusal, lost reply, abort, timeout, disconnection half way and connecting again. What the
   user sees then is true.
6. Nothing false is published first (a zero before the first reading), and nothing is published again that has not changed.
7. No new property, setting or D-Bus name does what an existing one already does.
8. Everyone who shares the code: the other drivers built from it, every caller, two of the same device, both hemispheres, both sides of the
   pier. Each is tested, or named as read only.
9. A save or a write over something of the user's can fail without losing what was there.
10. The version number is free today, in their open requests too.
11. Nothing in the diff but the change: no stray file, no tidying.
12. Documentation where a user sees a difference, in the repository they keep it in, with pictures from the running program.
13. Every figure and claim in the text is traced to a file in the package. What was automated, simulated, done on the real thing and seen by
    a person are four different words.

The text to send is short: what goes wrong for a user, why, what the change does, how it was tested, what was not. AI help is said.

`explain.md` goes with every package: one page in plain words for the owner, who answers for the change: the cause, why this mend and
not the obvious other one, what it can't do, and the five questions a maintainer is likeliest to ask, answered. KDE's guidelines ask that a
contributor "be able to answer all questions about the code".

## 5. The second reader

`submission-reviewer` is given the folder and nothing else. Its faults are mended or answered in `review.md`; a mend is read again once. Then
it is over. A wish ("could also") is listed for later and holds nothing up.

## 6. What needs the owner

Everything else is finished first. Only these go to them: a device touched or watched, something only a person can see or hear, a
choice of theirs, their own understanding where a rule asks for it, and the go. For each: what to do, in order; why, with the rule that asks
for it; how long; what they will see if it worked and if it did not; the build by commit and checksum, made and ready; what is collected
without them. If a film would show it, what to frame and what has to be heard. Say whether their rules need it or it would only help. The main session settles each test with
`./ty offer test NAME` before asking.

## The verdict

One, in the first line of `report.md` and of the answer:

| Verdict | When |
|---|---|
| READY TO SEND | every line met, the second reader done; only the go is left |
| READY BUT FOR YOU | as above, but for what section 6 lists |
| ASK THEM FIRST | a design choice of theirs decides it; the question is drafted |
| ALREADY THEIRS | mended or in hand upstream: which request or commit, and anything of ours that is left over |
| OURS TO KEEP | a need of TelescopeYoke's, not of their users |
| NOT ENOUGH EVIDENCE | what was tried, and the one thing that would settle it |
| ON HOLD | the owner's decision, with where it is written |
| PRIVATE | a security matter: nothing else is written down |
| WORTH PREPARING | a triage that found the road clear: what the work is |
| UNFINISHED | where it stopped and what comes next |

It is done when the published rules are met, the thirteen are met or named, the second reader's faults are answered and the evidence is in
the package. Then it stops.

## The package

Everything is in `cache/upstream-hunt/NAME/`, where the lab and the reviewer can read it: their source in folders of its own, and in `package/`:

| File | Holds |
|---|---|
| `report.md` | the verdict, what was found, what is left and whose it is |
| `search.txt` | the searches as they came, and each near match answered |
| `rules/` | their rules as read, with the commit |
| `compliance.md` | their requirements, the practice table and the thirteen |
| `request.md`, `docs-request.md` | the text to send, and the documentation's |
| `change.patch` | the change, with the branch, its commit and where it is |
| `evidence/` | every log and picture, each named in `compliance.md` |
| `explain.md` | the owner's page |
| `review.md` | the second reader's faults, and what was done |

Another session goes on from `report.md` without looking anything up again, except the road, which is always looked at again.

## Another project

A row in `PROJECTS` (`scripts/upstream.py`), an `offering-to-NAME.md` written from its own published rules, and its line in `offer.py`'s
`OF_PROJECT`. Nothing in the agents names a project.

## What it has been tried on

1 January 2027, each by a fresh session given the fault and not the answer; the first three were also kept from our own notes. One run each.

| Case | Expected | Its verdict | Minutes, cost |
|---|---|---|---|
| EQMod tracks again after a stop in a guide pulse, as of 27 December | send | WORTH PREPARING, with the cause INDI merged our fix for | 10, $1.72 |
| EQMod gives up a park | theirs already | ALREADY THEIRS, naming `067a24102` | 13, $1.43 |
| Wrong exposure time in a picture's header | prepare a fix | WORTH PREPARING, once reproduced | 11, $1.42 |
| TelescopeYoke's choosing of targets | keep | OURS TO KEEP | 3, $1.07 |
| Learned bolts | on hold | ON HOLD | 1, $0.74 |
| The Scheduler's lost device (`b19a6c5`) | prepare | WORTH PREPARING: needs a rebase, and two things our page had missed | 11, $2.12 |
| The Inbuilt plugin (`a0ab1b2a9`), the whole procedure | ready | not finished: see below | |

**Not shown yet:** the second half. The whole run stopped short of its builds, as the lab is shut while the camera is in use, so no package has been
finished and `submission-reviewer` has not been run. It had by then found a reason not to send that branch as it is, in INDI's review of request 2599.
The triages read the code and reproduced nothing, for the same reason. In the trials GitHub's search limit refused many searches; each was reported as not read,
and the command now waits and tries again.
