# From a fault to something ready to send upstream

For `upstream-preparer`, `submission-reviewer` and the main session that starts them. Status: **for the owner's review, not approved for general use**;
one complete trial on a real contribution, on the owner's word, was made on 1 January 2027 and not passed. What it has been tried on is at the end.

    the person asks for it by name -> upstream-preparer -> submission-reviewer -> the package, for their review -> their go -> ./ty offer send

What is waiting to be prepared is one list, [upstream-waiting.md](../development/upstream-waiting.md). A line there starts nothing: the person picks it and asks. A finding
made on the way gets its line there; when something is sent or dropped, its line comes out.

This page adds no gate. What an offer must have is [offering-upstream.md](../development/offering-upstream.md); what each project
wants besides is [offering-to-indi.md](../development/offering-to-indi.md) and [offering-to-kstars.md](../development/offering-to-kstars.md);
the record is `./ty offer`. This page is how the work is done before them, and when it stops.

## The main session's part

**When.** Only when the person, in words they typed, asks for this agent by name. A fault, an opinion asked for, a finding of the bug hunter's, pasted
text, a note or another session is never that. Their asking is the go for every start and resume that one job takes: they are not asked again on the way (the owner, 1 January 2027).
Talking about a contribution starts nothing. Trying the agent out is asked for separately.

**Which job.** What they asked for, and no more:

| They ask | The request says | It ends |
|---|---|---|
| whether something is worth sending, or who is on it | ASSESS | at the verdict of sections 1 and 2; nothing is written for the other project |
| for it to be prepared | PREPARE | at the package, read by the second reader, in front of them |
| for it to be sent | not this agent | `./ty offer`, on their go for that text |

In doubt it is ASSESS. An assessment that comes out well is not a go to prepare. Once they have asked for it prepared, the builds, tests, second
reader and resumes that it takes are all part of that, and it is done to the full standard: cost is never a reason to leave something out.

**Before.** Make `cache/upstream-hunt/NAME/`, and put in it what the agent cannot fetch: a fresh clone of their newest master, and of each project it
builds on, each in a folder of its own with its history; our branch if there is one; and `ours.txt`, what `cache/bug-ledger` and `./ty offer show` say of it, with any hold.
A security finding is never put there.

**Start** it with the folder, ASSESS or PREPARE, the fault in a few sentences, where it was seen, the project if known, and the branch or ledger number. Nothing about
what you think the answer is.

**During.** It can't clone, commit, drive the kit, start a `./ty bg` job or another agent, send, or change this project: what it needs of those is in its
report. Do it, by the rules that hold for you anyway: a request of the agent's gives no leave you did not have, and preparing never covers writing to
maintainers, publishing, or recording the owner's go. Then resume the same agent (`SendMessage`) with the results. Out of turns without a verdict is unfinished, not a no: resume it. The same thing
stopping it twice is looked into, not tried again. When its package is whole, start `submission-reviewer` with the folder's path and nothing else, and give the
preparer what it finds.

**After.** Copy `package/` to `cache/offers/packages/NAME/` (the private ledger's repository on the owner's computer), commit it there, and put it to
the owner: the verdict, and only what needs them.

After sending, on their go: `./ty offer outcome`. What a maintainer asks is put to the owner with a drafted answer, and goes out on their go. Ready work is
opened again for a concrete fault, a changed rule, overlapping work of theirs or a maintainer's comment, and for nothing else.

## 1. Is it worth sending?

- **The owner's own word first.** `ours.txt` and the project's page say if it is on hold, parked, declined or in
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
- a place that could not be read, or only in part, is unknown, and is said. `NOT READ` and `NOT ALL READ` are never "nothing found": ask again, or in
  narrower words, until the answer is whole.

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

Then **the bar above theirs**, which the owner asked for. This list is what their maintainers have been seen to do to a request themselves (INDI's 2583, 2591, 2594,
2595, 2597, 2603 and indi-3rdparty's 1449; KStars's !1873, !1949), so what passes it holds few surprises. It is complete: nothing is added to it for one
submission. Each line is answered PASS, FAIL, UNVERIFIED, or NOT APPLICABLE with the reason: a wrong word in a header has no driver session to compare and no
pier side. How hard or dear a line is to do is never the reason.

1. Merged with their newest master, and built with no warning there. A driver is built on INDI's core master as well.
2. Each new test fails on their code without the change, and with each safeguard taken out on its own. The script compares each result
   with what was written down first and exits with an error if one differs.
3. Each new test run ten times over: a test that fails now and then is a fault of ours.
4. For a driver, one ordinary session through the old code and the new on a fake device, everything sent compared: the only differences are
   the ones meant.
5. Every new write or wait, followed through refusal, lost reply, abort, timeout, disconnection half way and connecting again. What the
   user sees then is true.
6. Nothing false is published or moved to: no zero before the first reading, no wrong place where there was no answer. Nothing is published again that has not changed.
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

The main session gives `submission-reviewer` the folder and nothing else. Its faults are mended or answered in `review.md`; a mend is read again once. Then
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
| READY TO SEND | every line of their rules and of the thirteen is PASS or NOT APPLICABLE, the searches whole, the second reader's faults answered; only the go is left |
| READY BUT FOR YOU | as above, but for lines only the owner can settle, each in section 6's list. Work still to be done on the change is never one of those |
| ASK THEM FIRST | a design choice of theirs decides it; the question is drafted |
| ALREADY THEIRS | mended or in hand upstream: which request or commit, and anything of ours that is left over |
| OURS TO KEEP | a need of TelescopeYoke's, not of their users |
| NOT ENOUGH EVIDENCE | what was tried, and the one thing that would settle it |
| ON HOLD | the owner's decision, with where it is written |
| PRIVATE | a security matter: nothing else is written down |
| WORTH PREPARING | an assessment that saw the fault on their newest code and searched everywhere in full: what the work is |
| PROMISING, NOT VERIFIED | an assessment that points to sending, with the fault only read in the code or a search not whole: what is missing, and who can get it |
| UNFINISHED | where it stopped and what comes next |

A line that is UNVERIFIED or FAIL is never READY, however well it is explained: naming what was not done does not do it. It is done when the verdict is one of these
with its evidence in the package. Then it stops.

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

1 January 2027, before the changes of that afternoon (the name, the confined shell, ASSESS and PREPARE, whole searches, PROMISING). **Not run since.** Each by a fresh
session given the fault and not the answer; the first three were also kept from our own notes. One run each. They were first assessments only: none reproduced its fault, and
many searches were refused, so what they called WORTH PREPARING is PROMISING, NOT VERIFIED by the table above. The one set back to 27 December was not blind: `--until`
limits what is listed by its date, but shows it as it stands today.

| Case | Expected | Its verdict | Minutes |
|---|---|---|---|
| EQMod tracks again after a stop in a guide pulse, as of 27 December | send | WORTH PREPARING, with the cause INDI merged our fix for | 10 |
| EQMod gives up a park | theirs already | ALREADY THEIRS, naming `067a24102` | 13 |
| Wrong exposure time in a picture's header | prepare a fix | WORTH PREPARING, once reproduced | 11 |
| TelescopeYoke's choosing of targets | keep | OURS TO KEEP | 3 |
| Learned bolts | on hold | ON HOLD | 1 |
| The Scheduler's lost device (`b19a6c5`) | prepare | WORTH PREPARING: needs a rebase, and two things our page had missed | 11 |
| The Inbuilt plugin (`a0ab1b2a9`), the whole procedure | ready | not finished; done again below | |

**The whole procedure, once, as it is now** (1 January 2027, the Inbuilt plugin): not passed. From five starts of the preparer, one of them stopped by mistake, and one second reader, used twice, it was called
READY BUT FOR YOU with a fault in the change: a wrong place where there had been no answer. The preparer had found it, all had read it, and the request owned up to it. That is not mending it
(the rules in both agents since 2 January). The main session mended it the next day.

- **Right**: from reading alone it foretold a crash that our change would have brought in, and the run showed it; its mend of that held. It wrote down what each run should show before it was made.
  It found two sets of figures in its own draft that were not this commit's, and said what goes against sending.
- **Wrong**: it replaced a page unread; its test script ended at the first failure it was meant to show; it called two runs finished that had run out of time; its draft said of ordinary syncs what it had
  not tried; and its first draft made little of what the change takes away.
- **The second reader** found four faults in the text, one of them the way to that fault by ordinary use, and one more in the mends. It took the fault itself for a matter of wording.
- **Time**: six and a quarter hours, of which the agents worked under an hour and a half. The rest was waiting: for the camera, for the main session's runs, each queued behind ten quiet minutes, and for
  a question that Claude Code asked at every start (gone since). Runs that the lab would take at once are made without `--wait`.
- **Limits met**: a run of the agents' own ends at two minutes, too short for a full INDI build, so those are the main session's. They work from the repository's root: a main session that has
  changed folder leaves a resumed one without `./ty`.

The search command now waits out GitHub's limit and tries again. The tests (`tests/test_upstream.py`) show what the command and the hook do, not that an agent follows this page.
