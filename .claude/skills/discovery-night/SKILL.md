---
name: discovery-night
description: Within nightly-setup (load that first for any night's plan): choosing a discovery night's targets: novae in M31 and M33, transients, Tabby's star and its companion's transit windows, AAVSO campaigns, exoplanet transits, and the research or papers behind them. Use for those once nightly-setup is loaded, or when asked about the research alone.
compatibility: telescopeyoke at the telescope, set up and focused (nightly-setup), with a reference for each field or a first night to make one
allowed-tools: Bash(./ty askedfor) Bash(./ty instrument) Bash(./ty instrument --json) Bash(./ty plan) Bash(./ty plan --json) Bash(./ty plan --brief *) Bash(./ty plan --date *) Bash(./ty outlook) Bash(./ty night) Bash(./ty night --json) Bash(./ty research) Bash(./ty research *) Bash(./ty context) Bash(./ty patrol * --plan) Bash(./ty starwatch * --plan) Bash(./ty candidates) Bash(./ty candidates *) Bash(./ty watch-run --once) Bash(./ty transits) Bash(./ty transits *) Bash(./ty brokers) Bash(./ty literature *) Bash(./ty archive screen *) Bash(./ty investigate) Bash(./ty investigate *)
---

# Discovery night

The discovery programmes are the owner's choice of night, made at their
rig; for another person, only when they ask for discovery
(`docs/discovery.md`). The kit (`./ty onboard --no-check`) says which
filters and camera a patrol can use.

The night is `docs/discovery.md`, "Running a discovery night"; the patrol
is `docs/agents/setup-routine.md` step 6b.

0. Asked what's interesting tonight, the outlook or tonight's plan: what
   to look at through the telescope, from now. One message of tool calls,
   all at once, then the answer:
   - the research as jobs, each with its own log (`./ty jobs`):
     `./ty bg brokers -- ./ty brokers; ./ty bg archive -- ./ty archive screen --batch 200;
     ./ty bg investigate --after archive:ended -- ./ty investigate`
     (the research goes on; it is not the answer);
   - `./ty plan --json` (about 30 seconds): the facts for the briefing, every
     candidate with its best time, past runs and what missing tonight costs;
   - `./ty outlook` (the kit, the sky, the candidates worth a second look);
   - asked to compare the forecasts or models: `./ty tonight --forecast`
     (the forecast centres side by side, hour by hour), its table in the answer;
   - the last night's notes, where `CLAUDE.local.md` keeps them: what was
     patrolled and how the sky really was (fog the forecast missed);

   The stars other projects ask for (kind `asked for` in the plan)
   are candidates, in no plan until agreed. Weigh each with our own programmes
   by what it would establish, how soon the same chance comes again
   (`./ty askedfor --days 400`) and the time it takes; recommend those worth it,
   and say what each would displace. Being visible, or having a date, is not enough.

   Write the evening's briefing from those and publish it
   (`docs/night-planner.md`), then answer, short and in plain words, at most
   about eight lines and the page's address:
   - The kit first, from the outlook's `KIT` lines (`./ty instrument`
     says the same at length): which camera and light path, and what its
     science is ready for. A programme that is `blocked` (calibration
     missing) can't be searched or measured however clear it is, and one
     on a `reference night` only makes this camera's reference: say so,
     and when commissioning is owed (`FIRST`: masters, filter focus
     offsets, references, each band's depth), a step of it that fits
     tonight comes before repeating a patrol. A `!` warning about the
     camera's profile is said as it stands; config.toml is the person's.
   - Each step's filter and why: L for a nova or transient patrol (the
     most light, and the band its references are in); R, G, B or a
     narrowband filter only where a goal asks for it and its band is
     calibrated. No filter's science is weighed against another's until
     both bands' depth is measured on this camera; say so rather than
     guess. Variable-star campaigns asking for V are not for a camera
     whose band is not V (`photometry_band`).
   - The plan (`PLAN`): when it can start (setting up is not counted), the steps in order and why each, in a line or two.
     Adjust it from the notes and say so: a field the fog spoilt last night
     is worth repeating. With no steps, say why (no clear spell, or not
     enough left) and what to try if the sky clears where they are; their
     sky beats the forecast.
   - The other choice (`OR`): each big target in a few words, how much of
     the frame it fills or its mosaic, its best time, and whether it is new.
   - The sky in one line: the clear spell, the Moon, dew or fog.
   - A `CANDIDATE` not in the plan: one line, and whether it is worth
     swapping in.
   - Only when present: a `LEAD UP TONIGHT` (why it is interesting and what
     one look settles), a whole transit from `./ty transits` (planet, depth,
     window, whether the timing is wanted), a `SUPERNOVA` bright enough to
     catch (mag 14 or brighter) or in a field the plan visits, an `EVENT`,
     a `STALE` feed (never given as tonight's), `SKYLINE`.
   - Nothing else: no papers, no research queue, no AAVSO list, no
     background jobs. `./ty night --json` only for a field the outlook
     leaves out. A candidate the notes rule out is dismissed at once
     (`./ty candidates FIELD --dismiss ID --reason ... --note ...`),
     never planned for.

   When those jobs finish (`./ty jobs --watch` says so), a follow-up message only if there is
   something to say: a survey transient bright enough for this camera (its
   magnitude, whether it is brightening, its best time), a lead
   `./ty investigate` found unexplained and watchable, or a job that failed
   (its exit line and its log's last lines; fix it in the background).
   Otherwise nothing.

   `NEW TRANSIENT`: weigh it by docs/discovery/design.md, "What is worth dropping
   everything for". T CrB erupting, or a young supernova on a near galaxy found within two
   days (`./ty brokers --watch` marks exactly these `URGENT`), is said first, before the plan. The night's agreed work is interrupted for one of these
   two without asking (docs/charter.md): `./ty schedule defer`, follow it, say so, then the
   deferred step again. Anything else on the list waits for the talk;
   `./ty bg coverage -- ./ty brokers --coverage NAME` says who has measured it already (5 to 7 minutes; never hold an urgent one for it).

   Asked for the research or the papers: `./ty research` and `./ty night`'s
   `papers`. Then the research queue in one line (waiting, to ask again,
   unexplained), the next lead to look into and why it was flagged, the
   most intriguing one already looked into (never a likely-explained one as
   the best open one), and one line per paper on Tabby's star or dipping
   stars (its `abstract` read): what it claims, how sure in its own
   words quoted exactly and whole, and what it changes for a programme;
   then mark them read (`./ty literature --read ID...`). A paper is
   something to read, never a result of ours.

   Asked for more of the night (the programmes, other fields, AAVSO): from
   `./ty night`: each programme's `best_in_clear` time, length and
   `last_run`; `other_fields` (novae in M31 and M33 only, elsewhere a
   supernova watch); the AAVSO `campaigns` by AAVSO's priority and whether
   the star's range reaches about G 17 (16 in fog).

1. `./ty patrol m31-panels --plan` (or `m31-novae`, `m33-novae`): read it
   out. Anything marked NO is said once; the focus line comes before going
   on. A panel's first good night becomes its reference by itself.
2. At once, as part of the plan: `./ty bg patrol -- ./ty patrol m31-panels`. Say it has
   started, then each panel's result; never a line per frame or per plate
   solve. Tell them at once only if frames stop being kept
   (`./ty watch-run --once` to check). The patrol moves the mount only through the project's
   own GoTo and imaging, with their checks.
3. When asked, or when the plan says it is due: `./ty starwatch tabby
   --plan`, then `./ty starwatch tabby` (a 10-minute look); `./ty transits`
   lists whole transits tonight; on a rig whose nights are for discovery
   (the owner's: transits come first, AGENTS.md), a whole one goes into
   the recommendation at its time without being asked. The night's plan is
   the schedule: each patrol, look and transit goes in with `./ty schedule
   add` (`--not-before` for a window) and `./ty schedule run` starts them.
4. Each panel's answer: how deep it reached and how many candidates are
   unexplained. The night-note bullet for each step comes from
   `./ty outcome SESSION` (the schedule also says it when the step ends):
   frames asked, taken, accepted and stacked, depth, and whether it was
   searchable and worth it, with what limited it. Show each `patrol-N.png`
   before calling anything a find.
   An unexplained candidate also goes to the person's phone by itself,
   and the patrol takes a second look at once.
5. For a candidate: `catalogue-researcher` with its place, then
   `candidate-vetter`. A claim is `/claim ID`, the person's to start.
6. At the end: `./ty patrol --sweep` searches anything not yet searched.

A candidate is only interesting once `./ty candidates` shows it seen on
more than one night.
