# Offering something to another project

What holds for every project, and how it is enforced. What one project wants besides is on its own page:
[INDI](offering-to-indi.md), [KStars](offering-to-kstars.md). Those were read from the projects' own rules on a date; **their rules as they
are now always win**, and an offer lapses when they change.

A finding becomes a fix by way of [bug-hunting.md](../agents/bug-hunting.md), which also says how our own telescope can show it, and why that
decides only between findings otherwise alike.

## Every offer
The lines here and on the project's page are the checklist `./ty offer matrix` asks for, each with its evidence.

- [ ] The project's own rules were read for this offer, at its newest master.
- [ ] Before the fix was begun, their open and recently merged requests, newest commits and issues were searched for the same fault, by its symptom and
      by the code it is in.
- [ ] The same was searched again just before it goes out. What someone else has mended is taken out of ours, what is left stands by itself, with its
      own test, and their work is named in the text.
- [ ] The projects the change builds on were searched too (for a driver, INDI's core; for KStars, INDI and StellarSolver), what is merged but not
      released above all, and the fault was seen again on the newest of each, without our change.
- [ ] The fault was reproduced on their code without the change, and the cause is shown, not supposed.
- [ ] What a person saw or heard is given as theirs, with when; what an instrument or a log says is given as that; what is inferred is called so.
- [ ] What was not tested is said, by name: models, platforms, conditions.
- [ ] Figures before and after are from the same measurement, with how many times it was done.
- [ ] A second reader, not the session that wrote the change, was given the branch and the text, asked to prove them wrong and to hold them
      against the project's rules. What they found is mended or answered.
- [ ] AI help is said, and a person answers for it.

A film is worth making where our kit can show the change. It is never instead of the test, the log or the figures, and never a condition: where
there is none, say why.

## How it goes out

    ./ty offer new NAME --to indilib/indi-3rdparty --repo CLONE --branch B --title "..." --body FILE
    ./ty offer matrix NAME > cache/NAME.json        fill it in, then: ./ty offer matrix NAME --fill < cache/NAME.json
    ./ty offer proof NAME tests --says "..." FILE   and rules, without, hardware, video, review
    ./ty offer proof NAME dependencies --on indilib/indi@COMMIT --says "..." FILE
    ./ty offer others NAME                          their requests on the same files; each is answered (--answer NUMBER --says "...")
    ./ty offer check NAME                           what still stops it
    ./ty offer go NAME --words "what the owner typed"
    ./ty offer send NAME -- git -C CLONE push fork COMMIT:refs/heads/B
    ./ty offer send NAME -- gh pr create -R indilib/indi-3rdparty --head ACCOUNT:B --title "..." --body-file FILE
    ./ty offer outcome NAME sent --url ...          later: changes asked, merged, released, declined, withdrawn

- `without` is the new test seen to fail with the change taken out. `dependencies`, `rules`, `hardware` and `video` can be `--not-needed "why"`; the others can't.
- **Tests belong to a commit; the rest belong to the change.** A rebase alone asks for the tests again. An edit asks for everything again. A hardware
  test made with a slightly different build (a version number, say) counts only with `--tested COMMIT --differs "how, and why it still counts"`.
- **The owner's go** is looked for in what they typed on this computer after the offer was begun. Text they pasted doesn't count, nor what another
  session says for itself; their own words passed on and marked as theirs do. The whole message is shown and kept: read it for a condition or
  a no. A go is not asked for twice when the change since is not a material one (`--unchanged "why"`).
- **`send` looks for others' work again by itself**, every time: their requests, open or changed in the last 90 days (the newest hundred or so), that touch
  a file ours does, the lists every change adds a line to left out (`CMakeLists.txt`, `kstars.kcfg`). One not answered, or changed since it was, stops it. It can't see the same fault mended in another file, nor an issue: that
  is the search by symptom, on the checklist. On 29 December 2026 INDI's lead developer had, at 08:20 UT, offered two of the four mends in our
  `end-guide-pulses` ([1458](https://github.com/indilib/indi-3rdparty/pull/1458)), and nothing of ours said so.
- **`dependencies` is the fault run once on the newest of each project ours builds on**, the commit named. A mend there can be in any file, so files are
  not compared: `others` lists every commit since the one tried, `send` stops while there are any not answered (`--answer OWNER/REPO --says "..."`),
  and a new one there asks again. On 29 December 2026 our `tracking-while-parking` for `indi-3rdparty` turned out to be mended already in INDI's
  core (`067a24102`, 25 December, not in a release).
- `--kind docs` needs the rules, the checklist and the review. `--kind words` (an issue, a comment, a listing) needs the go for those very words.
- KStars's form is filled in the browser: `./ty offer send NAME --browser` runs the same check and opens it for 30 minutes.
- An exception is `excepted` in the checklist, with the address where the project's maintainer agreed to it.
- What an attacker could use is not written in these records or anywhere public. It is `--kind words` with a title that gives nothing away, its text
  kept outside the checkout.
- Weakening any of this, here or in the code, takes the owner's word.

## What is enforced, and what is not

| Safeguard | By |
|---|---|
| A push to the project or to our public fork of it, a request, an issue, a comment, a `gh api` or `curl` write there | Refused by `guard.py`, whatever session or agent types it |
| The project's new-request, new-issue, private-report and edit pages in Claude in Chrome | Refused until `--browser` has opened that project |
| A checklist line unanswered, evidence missing or altered, tests on another commit, a review of other text, no go | Refused by `offer.py` |
| Someone else's request on the same files, not answered or changed since | Refused by `offer.py` at sending |
| Commits in a project it builds on, newer than the one the fault was tried on and not answered | Refused by `offer.py` at sending, for the projects named |
| Another branch, title, text or project than was checked | Refused by `offer.py`, which asks the fork what it holds |
| That every project it builds on was named, the evidence is true, the reviewer independent, the go meant for this | Judgement. A record can be filled in falsely |

**It does not see:** what a script file or a Python program sends; email; a comment typed into a page that is already open, or a button pressed on one;
a session started in another folder, which has none of this project's hooks; a person at the keyboard. GitHub can't close these: the sign-in
that opens our requests is the one that would have to be refused.

The gate is on where `cache/offers/` exists, with `owner.json` naming the owner's accounts (`{"mine": ["ACCOUNT"]}`). A fresh checkout has none, so
someone else's work on their own fork is left alone.

## The ledger

`cache/offers/NAME.json`, ignored by git; make the folder a link into a private repository to keep it. `./ty offer list` says where each stands, and
`--markdown` gives those that were sent as a table, for the page on the owner's site. What became of one is written there with `outcome`.
