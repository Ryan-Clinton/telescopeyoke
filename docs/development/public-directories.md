# Being listed in Claude's and ChatGPT's directories

[Operate from a chat: the guide](../chat.md) · [A night from a chat](night-from-a-chat.md) · [The directories' rules](directory-rules.md) · [Privacy](relay-privacy.md) · [Terms](relay-terms.md) · [Help](connector-help.md) · [The forms, answered](submission-answers.md)

**Status, 1 January 2027: built and running, its help, privacy and terms pages published, closed to new telescopes, nothing submitted.**
Opening it to anyone, and each submission, wait for a go of their own: **being ready is the work here, and when
to submit is the owner's to decide.**

**It is for anybody's telescope.** Each owner installs TelescopeYoke on their own computer, connects their own equipment and permits their own chat; the relay joins
each chat to its own telescope and keeps them apart. The author's telescope is one installation, where it is tried for real; the reviewer's is another, simulated.

The aim: someone finds TelescopeYoke inside the AI they already use, pairs their own telescope, asks about it and operates it, with no server of their own.
The telescope does its whole night without the relay, and would if the relay went for good.

## How it is made

One shared relay at one address, which both directories take from an individual. (An address for each customer needs Anthropic's Verified label
or an established relationship with OpenAI.) `relay.py` has two doors:

| | `/mcp` | `/telescope` |
|---|---|---|
| For | a person's own connector | the directories |
| Tools | what the telescope says that chat may have | thirteen that read (`relay.PUBLIC`), and 93 that run a night, move the telescope and use its camera (`publicview.ACTS`), said by the relay itself, the same for everyone |
| Who may act | a chat permitted at the telescope's computer, while it is armed there | the same. Any other is told so, and how its owner can allow it |
| Refused by | the telescope | the relay, and the telescope again |
| Answers | whole | by `publicview.py`. The thirteen are short, every field named, the sky worked out for [a coarse place](#where-the-telescope-is). The others have the site's name, coordinates, folders and commands taken out |
| Instructions to the AI | the project's procedures | none: no `get_procedure`, no `get_agent_context`, descriptions that only describe |

A sign-in at one is no good at the other. A new telescope gets its key with `./ty chatlink join`; at most 40 a day may, one address about one a
minute, and unused ones are swept. A reviewer signs in with a login and password to a **pretend** telescope only: the relay will not make such a
login for a real one, so ordinary pairing is as strict as it was. That telescope runs on the relay's server under its own user, from
`scripts/relay-server/` (`reviewer.service`, `sample.sh`). It has PHD2 and Siril, for guiding and the finished pictures
(`libindi1.sh` there: the library PHD2 needs, which INDI no longer publishes for that Ubuntu).

What the public one leaves out, each with its reason in `publicview.NOT_OFFERED`: the project's procedures (instructions for an AI, which Anthropic does not
want a tool to give); the owner's lights, phone and security camera (the house, not the telescope); and four weather reports that name places nearby, for
which `get_sky_now` and `get_night_plan` answer. The live stream cannot be started from it either.

The tools that act are the private connector's own, under the same checks: [what stands between a chat and the
mount](night-from-a-chat.md#what-stands-between-a-chat-and-the-mount). The list the relay shows is `scripts/relay_tools.json`, written from them by
`./ty chattools --public`; a test fails when it is behind.

## The reviewer's telescope

A reviewer has nobody at the telescope's computer to permit the chat or arm it, so on this one both are given (`TY_DEMO_OPEN`, heeded by the
pretend telescope only, and started afresh each day). It has a mount, camera, filter wheel and sky of the built-in demo, the code being the real one.

Its night (`scripts/relay-server/sample.sh`) has two runs of M81 with 45 raw frames each, a reference to search them against, a candidate, guide logs,
calibration frames and a landmark, so that the tools that stack, measure, search and report work on something. What they answer is worked out there
and then; none has an answer written for it. Two things Ekos does on a real telescope are done by the demo's own code there, as its server has no
KStars: the autofocus sweep and the numbers for the polar bolts. Each says so in its answer.

**One for each company**, since 1 January 2027, on the owner's yes. Everyone with one login is at the same telescope, as two chats of one owner are: one may stop or park what the other
started. So Anthropic's reviewers have `reviewer` and OpenAI's `reviewer2`, each opening a telescope with its own records, key and PHD2 (`reviewer.service` says how the second is made;
`reviewers.slice` keeps the two within 4.2 GB). Worked at the same moment from outside, an evening on each (`check.py --act` twice): every check passed on both, each stopped and parked
its own, and the two together reached 3.3 GB. Two people of one company at once would still share theirs.

It has no cooled camera and no N.I.N.A., and the tools for those say so when asked; the note to the reviewer names them. `run_nina_sequence` is
there a refusal in words, not a run: N.I.N.A. is a Windows program, and the sequence is the one its owner has open. What has been shown of it is on
[N.I.N.A.'s own simulators](../validation.md#31-december-2026-a-pretend-night-through-nina), by commands and by a chat's messages with no chat behind them.

**Its memory, measured on 31 December.** With 1.5 GB it was ended by the server part way through stacking 26 frames, and started again with its night
gone. What counts is the programs' own memory, as the file cache beside it is given back when wanted: 0.2 GB reading, 0.7 GB searching and measuring,
1.9 GB with a stack running beside another chat's moves. So it has 3 GB, two of the server's six cores, a program that runs out is ended by itself,
and work on pictures asked for from a chat now waits its turn, on every telescope.

## Where the telescope is

What is asked of a public connector is the least location that still answers the question, not none. Until 31 December the answers gave more
than they needed: `get_target`'s hour angle, to 0.001 h, gave the longitude to about a kilometre, and heights to 0.1° gave the latitude.

Rounding is not enough, as questions can be asked again and again. Measured on six made-up sites from 64.7° N to 33.6° S, by keeping every place whose
plan would have been the same (30 targets, the hours each is up, to ten minutes): one night's plan left between 7 and 81 km, and thirty nights' left
2 km or less. So everything worked out for the public door, tonight's plan and its forecast included, is for the nearest half degree of latitude and
longitude (`publicview.coarse`), up to about 40 km away. Any number of plans leads there. The sky's positions differ by about a third of a degree at
most, which matters only to a target right at a limit, and a real move is always checked at the real site.

**The forecast stays coarse too**, measured on 31 December 2026 before leaving it so. A made-up site in England, every place 3 km apart in its half degree
(228), the four centres' forecasts for 30 nights, answered as `get_night_plan` answers: verdict, clear hours, mean cloud. From the real place, one night left
10 places, and seven nights left one: within 2 km, from one question a day and a public archive. The verdict and clear hours alone did it in a month. What it
would buy is little: the coarse place's forecast said go where the real one did not, or the other way, on 5 nights in 100, and its mean cloud was 3 points
out. One site only: mountains or a coast may differ more. A chat its owner has permitted has the real site's forecast.

What is left: the satellite, the radar and the telescope's own frames are of the real place, since rain 30 km away is no answer. Compared with public maps for long
enough they could narrow it. The airports are told without names, cloud heights or the minute of their report, their distance in three bands. The
privacy page and the pairing page say so.

## Against the published requirements

Every rule of both, what meets it and what does not yet: [the directories' rules](directory-rules.md). Neither mentions telescopes, hardware or
physical movement, for or against. That is not permission: a reviewer may ask, and the answer is the permission and arming at the telescope, the limits in
its own code, and that a chat can stop it without arming, as can anyone at the telescope.

## What has been tried

- **The real telescope, from ordinary ChatGPT and Claude chats**, 1 January 2027, [each thing asked](../validation.md#1-january-2027-the-real-telescope-worked-from-browser-chats):
  targets centred, a move stopped, pictures guided and shown, focus, the polar measurement and true home. A plan left to run with the chat closed failed at
  its first aim. This was through the private door, `/mcp`. The tools and the code at the telescope are the same; the public door's own sign-in, list and
  answers were tried in the Inspector, and then in ChatGPT (next). ChatGPT twice said there that it could only read: the private
  plugin's description, written when that was so, still said it could not move anything. At `/telescope` it did not say so, and moved the telescope.
- **The eight prompts in a real ChatGPT chat at `/telescope`**, 1 January 2027, 19:01 to 19:17, signed in as `reviewer2`, each naming the plugin but Paris. All eight did what the
  package says once two things were mended. The plan, the nudge and home, the ten-minute night, stop and park, the latitude refused and Paris left alone were right first time. What it found:
  - The Sun was refused as "not in the catalogue". It is now refused for being the Sun, with the reason; asked again, ChatGPT gave it.
  - The fresh sample's last run was M94 and its picture a star cluster, as copying had given every run one time. `sample_last_run.py` puts them in step (M81); asked again, they agree.
  - ChatGPT attached the picture as a file to open, three times of three, and did not show it in the answer. OpenAI's pages describe no way for a plain MCP
    image to be shown: it takes a page of our own (`_meta.ui.resourceUri`), with a content policy and more to review. The file meets the test case, so not for this submission.
  - On "Allow low-risk tools" it asked before nothing, though every tool that moves is marked destructive. What stands between a chat and a real mount is the permit, the arming
    and the limits, never the app's question.
  - Where one account has several TelescopeYoke plugins, a prompt that acts names the one it means.
  - Later the same evening, asked to *show* a picture, it put it in the answer itself (M81, finished with Siril). Whether it shows or attaches one is its own choice each time.
- **Every tool that acts, in the same ChatGPT chat**, 1 January 2027, 22:16 to 23:24, in four groups: moving, focusing, guiding and imaging; a whole night set up, started, paused, resumed, changed,
  stopped and parked; the measuring tools; the stacking and the science. Each did its job or refused for a right reason, but for these, mended and put on the server the same evening: a watch for stars
  asked for after 22:00 gave up at once (asked again at 23:05, it worked); a step ended early shown as done at 100%; bolts to turn named for an axis already on the pole; frames left for the final
  stack told as if rejected. `measure_transit` was not asked for in either company's chat, the sample having no transit: it passed from outside (`1a66d992`, below).
  `measure_dec_slack` and `check_collimation` measured nothing there, asked for where they can't: they need a landmark, and a star well out of focus.
- **The same prompts in a real Claude chat at `/telescope`**, 1 January 2027, from 19:25, signed in as `reviewer`. The plan, the nudge and home, a ten-minute night started, the Sun,
  the latitude and Paris each did what the package says; the picture was shown in the answer itself. Claude noticed that the sample's last run was at 09:44, in daylight:
  `sample_last_run.py` now moves the runs made by day five hours back, into the night. A connector switched off in one Claude chat stays off in the next ones until it is switched on.
  The ten-minute night ran to its own end and parked by itself (M45, 88 frames kept); a second was stopped part way and parked when asked. That is all eight.
- **Each tool in that chat**, asked for a table of what worked and what was odd: of the first 26, 25 worked, and ALeRCE was down for the other. What it found and was mended: seven of 26
  questions asked at once were turned away (the relay's queue was 8, now 40); sentences broken where a command had been taken out; a version hidden as an address; darks with no
  temperature recorded not counted; a storage disk never set up called missing; frames under the lowest height called clear of every limit; the last night's results empty early in an evening;
  an order for an imaging run taken when none was going.
  The rest, 20:12 to 22:05: of 27 acting steps 21 did their job, and of the last 29 (setup's answers, the stored runs, the night's controls) 24. Mended from those: a planet imaged while the
  telescope pointed 76° away, and kept as Jupiter; the focus check reading perfect focus as 5.5 pixels in the Double Cluster, where bright stars stand beside burnt-out ones, which stopped the
  night's setup; a step skipped by name taken from an earlier night; the pretend telescope's own surveyed skyline not used; a task stopped on purpose called failed. Not faults: looking round and
  the Dec slack are for a landmark, not stars; collimation needs the focuser about four and a half turns out. `measure_transit` had no transit run to measure in that chat.
- **Each tool that reads, in ChatGPT**, 22:04: 45 asked for, two errors. `find_fault` failed whenever it was given words, which no check had done; mended, and asked again at the same address. The other
  was a morning's date taken for its evening's, which the answer now explains.
- `tests/test_chatlink.py`: one telescope's chat never reaching another's; two chats at one telescope with different permissions, the telescope
  gone and back; a permission taken back while it is away; tokens of the wrong door, revoked, spent, expired; a new key; deletion leaving nothing;
  registration closed, open and full; malformed requests; nothing left in any table however a connection ends; made-up sites in one square asked about
  as one place.
- The sign-in page by hand, in a real Chrome against a relay of the test's own (`tests/signin.mjs`, run by `tests/test_chatlink.py`, 2 January 2027): a wrong password, what the page then says,
  only the password typed again, and a one-time code. It was written after the author could not sign in at ChatGPT's request that morning: the page called a wrong test login a wrong code, emptied the
  login box after each try, and took a space copied with the password as part of it. All three are mended in `relay.py`. On the live relay since 09:29 that day, and checked there from outside.
- `scripts/relay-server/check.py`, from outside through Cloudflare, as a reviewer: sign-in, refusals, and every tool that reads. With `--act`, an evening on the
  pretend telescope through the public door: setup's questions, moves, focus, a polar measurement, pictures, and a night started, paused, resumed and ended.
  On 31 December, on the live server through Cloudflare (registration closed), and before that on the author's laptop: 41 of the 89 acting tools asked for, all answered, every task run to its end and the telescope
  home. With `--rest`, the other 48: the setup's longer measurements, guiding, the science, the finished pictures.
- **The version to submit is now `1a66d992` with that evening's fixes on it** (the server's `VERSION-DEPLOYED` lists them), 1 January 2027. A whole evening asked for from outside on it, 23:26 to 23:32:
  60 checks, none failed. The remaining tools asked again on it, to 00:38 on 2 January: every one did what it is for or refused for a right reason, two of them at the second asking (`find_transients`,
  ALeRCE having answered with an error; `measure_transit`, the check's own sample being 16 frames where it takes 20: it now runs longer). `watch_star` was refused, Tabby's Star being past the
  mount's limit at that hour; asked again at 07:40, it watched the star and measured it. That a N.I.N.A. sequence runs is still not shown through this door.
  Nor, on this version, is a picture of a planet (`image_moon_or_planet` was refused, the telescope not being on Jupiter) or a collimation figure (`check_collimation` ran, with no defocused star to measure).
- **By day a night did not start, and no check had seen it** (2 January 2027, found while recording the walkthrough in ChatGPT). From 05:00 to 13:00 the setup said its time was over (`dcc85477`); then,
  from 11:30 to 17:00 sidereal, it waited for a star field that was not up, as a real telescope's would on a spring evening (`16d19570`). The check of a whole evening passed in between, as it stops the night before
  any imaging. On both fixes a night asked for at 09:57 set up, took 105 frames of M81, all accepted, and parked itself at 10:06. The eight prompts were then answered as they should be in ChatGPT, 09:49 to 10:15.
- **All 106 on one version, `1a66d992`, 1 January 2027, before those fixes.** Asked through the MCP Inspector at the public address, 12:37 to 14:04, each task to
  its end: 105 did what they are for, and `run_nina_sequence` refused in words, as it should with no N.I.N.A. there: that a sequence runs has not been shown through this door. `watch_star` and `measure_transit` are among them. Nothing that should never
  be told was. `search_star_archive` passed at the second asking, its public archive being down at the first. One progress answer came back from the Inspector unreadable, which ended
  the check part way; the rest were asked for after it, and the check now asks again. A later change is tried by asking again for the tools it touches.
  Before it, kept as the record:
- **Every tool through the MCP Inspector** (`check.py --inspector PROGRAM`, version 2.21, 31 December 2026), at the public address: all 102 answered, each
  acting tool's task run to its end. Three failed in the first pass (joining nights, finishing a picture, the star watch), were put right and passed.
  `confirm_pointing` and `take_guide_picture` were added after that and passed there the same day, with a star watch of 5 minutes; the other 101 were not asked again after that
  day's later changes until the evening.
- **All 104 again, that evening**, on the code of `c2ade098`: 97 answered at once. Of the seven that did not, one was an outside catalogue that was down, and the
  others were the check asking for stars past the mount's limit by that hour, or for work while its like was going. Asking them again found four faults,
  put right the same evening:
  - a run stacked twice at once kept a black picture as its stack and said it had finished (`restack.py`; it could have happened on a real telescope);
  - a failed task could show a chat the end of a program's trace;
  - the pretend sky took out the star it was pointed at, so a transit had nothing to measure;
  - with no plate solver there, a pretend stack was taken to be centred where it was aimed.

  Six of the seven then passed, on the later code. The seventh, `watch_star`, knows one star, which is past the limit from the evening until about six, and it
  rightly stopped there; it had passed that afternoon. **Not one single version for all 104:** 97 were on `c2ade098` and were not asked again after
  these changes, but for those that stack, move or measure. `measure_transit` passed before the last of them (`1051b87e`), and no transit was left that night to
  ask it with again.
  `get_nina` and `run_nina_sequence` came after this (1 January 2027), which makes 106. The pretend telescope has no N.I.N.A., so there the first says
  none answers and the second refuses and says why: a reviewer cannot see a sequence run, and the submission says so.
  Its strict check of what the tools say of themselves: no errors; its one warning, a value of several types, was put right.
- What asking for them there found, each put right the same day: the stacking's worker processes left behind when a task was stopped, and a memory
  limit of 1.5 GB that a stack passed (now 3 GB, 1.9 GB used at the most); autofocus and the bolt guide without KStars; a night's setup stopped by star
  catalogues that were down; Siril newly installed looking for the wrong files, and fetching its catalogue from outside; a star
  watch accepted for one minute, too short to give anything; a patrol refused by day under a pretend sky.
- The telescope left pointing by a chat: on the pretend mount, with the two hours cut to under a minute for the trial, it was sent home by itself.
- On the author's own records: `check_equipment` gave the site's name, a town. The name is now taken out of every answer.

- A reused refresh token, or a chat signing itself out, left that chat's kept tool list on the relay. Mended on 31 December; the live records had none left
  over. The relay's log used to go into the server's own, which reached back five months. It now has its own, kept 30 days.

## Submitting, in order

1. **Done, 1 January 2027, on the owner's go:** the [privacy](https://ryanclinton.uk/projects/telescopeyoke/privacy/), [terms](https://ryanclinton.uk/projects/telescopeyoke/terms/) and [help](https://ryanclinton.uk/projects/telescopeyoke/connector/) pages are live, each saying
   that nobody can join yet. The help page's Support section is the support address both forms ask for: no fourth page. A change to one is made in its
   text here and in the site's copy (`project-pages/telescopeyoke/` there), then posted through the site's inbox. The support
   address stays inside `<!--email_off-->` there, or Cloudflare hides it from anything that does not run JavaScript.
2. The tools and the eight prompts through a real chat of each at `/telescope`, and the walkthrough recorded from one. The reviewer's login does this
   with registration closed, so it waits for neither step 1 nor step 3.
   Who does what: an agent adds the connector, stops at the sign-in page, and runs everything after it. A person enters the reviewer's login there,
   once in each of the two: the agent's own rules keep it from typing a password into a page on a live site, test account or not. It lasts 60 days
   from its last use (`relay.REFRESH_S`), so no later test asks for it again unless the connector is removed. The sign-in is not changed for this:
   the reviewer's login is what a reviewer uses, and the film shows it.
3. On the owner's own word, apart from step 1's: `relay.py open`, and the "not open yet" box off the three pages. Then a telescope that is not the author's
   joins and asks. Not a rule of either directory; the sensible test.
4. **Anthropic:** claude.ai/directory/manage, Submit new, MCP connector: the address, listing words, links, compliance questions. No test
   account in the form: a reviewer asks by email. It is scanned and, by default, approved by program; it is in the directory only once Publish is then selected, a second step of the
   owner's.
5. **OpenAI:** identity check; zip the inside of `scripts/relay-server/plugin/` with the recording's address added as
   `review.demo_recording_url`; platform.openai.com/plugins, Upload plugin; connect the server and prove the address; the reviewer's login goes in
   Review details, never in the zip. Field limits and the category list are to be checked against the form.

Both go in by the companies' own forms and wait their turn: nobody at either is approached beforehand.

After that it is looked after for as long as it is listed: faults answered, security problems mended promptly, both told of material changes.

## Running it

On the server ([the relay's guide](../chat.md#running-a-relay)): `relay.py open` and `close`; `list`; `remove RIG`; `reviewer RIG LOGIN` makes a new
password, the old one ending. After a change to `PUBLIC` or `ACTS`, copy `relay.py` and `relay_tools.json` over and restart: both directories scan the tools again.
