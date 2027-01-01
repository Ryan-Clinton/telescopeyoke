# Commands

`./ty` is the single way in. Every line below accepts `--json`; those marked
*demo* accept `--demo`. What each command may do is classed in `policy.py`
(`./ty policy COMMAND`), and the sections here follow it.

## No hardware: reading, planning and files on this computer (never touches the mount's serial port)

| Command | Returns | Notes |
|---|---|---|
| `ty context` | plain-text briefing | *demo*. Start here. |
| `ty jobs` | the progress report: events that need the agent (each with its ID to ack), jobs running, waiting, blocked and queued with their step, operation, deadline, last line and end, those finished in the last 12 h, the computer (load, memory, disk, GPU), who has the camera and the mount, and any busy-until; `--json` (`schemas/jobs.schema.json`); `ty jobs NAME --tail 20`; `--watch` (one line per event that needs the agent, nothing else); `--wait JOB` (blocks until the job ends: done, failed, vanished, blocked or cancelled; exit 0 only for done); `--wait-event` (blocks until an event needs this session, prints it and exits: run in the background, its exit wakes the session); `--state JOB` | reads only. `--busy-until done WORDS` keeps the commitment until `--busy-until off WORDS`. `--ack EVENT WORDS` and `--busy-until TIME WORDS` write the jobs' records; `--stop JOB` ends a job as a kill would (hardware) |
| `ty bg NAME [--after JOB[:ended\|:released\|:MILESTONE]] [--needs camera,mount,cpu,gpu] [--kind finite\|service\|routine] [--why WORDS] [--wait] -- COMMAND` | the job's ID; it starts now or once what it is queued behind is done and what it needs is free | classed by COMMAND (policy.py): `ty bg x -- ./ty mount goto M27` moves the mount |
| `ty jobs --left`; `ty jobs --clear JOB WHY`; `ty jobs --name ITEM OWNER WHY` | what this session still owns or has left behind, and what ended sessions left; a dead entry off the lists (`dead` for all); who an item waits for. Run `--left` before saying anything is tidied | nothing moves |
| `ty bg NAME --later [--cold] [--by HH:MM] --why WORDS -- COMMAND`; `ty jobs --start-owed NAME`; `ty jobs --drop-owed NAME WHY` | work promised that cannot be queued yet: owed and NOT queued, shown to every session until a job of it ends well or it is dropped. An event when the camera is cold (`--cold`), and an hour before `--by`. `keeper.py stop` refuses to warm the camera over it without `--now WHY` | `--start-owed` is classed as hardware; the others write only the list |
| `ty capabilities` | what is available, motion limits, each component's state | |
| `ty status` | mount / camera / imaging / solver states | |
| `ty doctor` | readiness and every check | same as `doctor.py --skip-handset` |
| `companion.py check|report|watch FOLDER` | another observatory's night from its saved frames, PHD2 (`--phd2-log`, `--phd2`) and NINA's own log (`--nina-log`; `report` without a folder reads the logs alone; `--night`, `--tz`, `--nina-tz`/`--phd2-tz`, `--nina-offset`/`--phd2-offset`): what spoiled frames, where the time went, NINA's saves reconciled with the files; `--json` | reads only (`watch` keeps its own record under cache/companion) |
| `phd2.py status` | PHD2's state, its equipment and pixel scale, through its server | reads only |
| `phd2.py guide [--minutes M]` | PHD2 guiding where the mount points, no imaging: each minute's figures | **Moves the mount** by PHD2's pulses, and holds it meanwhile (others get `MOUNT_IN_USE`) |
| `phd2.py sim`, `phd2.py gpcam` | PHD2 on its own simulator; PHD2 looping on the real guide camera with no mount | no mount; `gpcam` uses the guide camera |
| `phd2.py strength ra|dec VALUE` | how hard PHD2 pushes on one axis (0.2 to 1), changed while it guides | changes PHD2's setting |
| `indimount.py serve [--at-home]` | EQMod and the guide camera's driver on INDI port 7624, for `[mount] link = "indi"` (run with `./ty bg`) | Hardware: takes the EQDIR port and forgets the native home. Refused unless the mount was switched on at home (`--at-home`, on the owner's word that it is there: put home by hand and left on, it is told to count from home), and under the motion lock |
| `indimount.py limits [--dry-run]` | INDI's own hour angle and Sun limits tried on the real mount, `serve` running on the build that has them; parks at the end | **Moves the mount**: every place asked for is one `mount.py` allows too |
| `indimount.py inbuilt [--dry-run]` | INDI's Inbuilt alignment plugin chosen after Nearest, without and with a sync, and a GoTo of 10° on each axis after each, `serve` running on a build with the mend; parks at the end | **Moves the mount**: refused on a build that does not say it has the mend, and no GoTo is sent if the place read changes |
| `indimount.py sim` | the INDI link tried on EQMod's own simulation | no mount, no port |
| `alpaca.py find`, `alpaca.py status` | the Alpaca servers on the network and their devices; what the configured Alpaca telescope says | reads only |
| `doctor.py --need mount,imaging` | the same check; succeeds only if every part named is ready (`planner`, `mount`, `goto`, `camera`, `imaging`; default `planner`; `camera` is the camera alone, `imaging` adds the plate solver; `goto` is the mount answering with nothing in its setting-up refusing a GoTo). With `--json`, `ok`, the exit code and `data.needed` agree: a part not ready is a `NOT_READY` error | the mount part fails on the example site |
| `doctor.py --report --skip-handset` | the check as text to post as a hardware report: the system, every check, the site's name left out | no `--json`; without `--skip-handset` it also asks the handset its firmware version and the mount's model, so it then belongs in the next table |
| `ty spot` / `ty spot NAME` | where in the garden the telescope stands, and every spot with whether its skyline is measured / it stands at NAME from now on (its own `spots/NAME.toml` and skyline; the first spot named takes what was measured so far) | |
| `ty plan` | tonight's facts for the briefing: the sky, and everything the night could hold with its windows, best time and past runs. `--brief FILE` puts the agent's written briefing on `planning.html`, refusing times that cannot be done, and one written from facts since changed or over a newer briefing; without it, says whether the kept briefing still stands; `--date D` a later night, writing nothing | *demo*; about 30 s; `schemas/nightplan.schema.json` |
| `ty outlook` | `ty night`'s answer as short text in the order an outlook is said: `recommendation` first (what to do with the clear spell, in order, and what is left out and why), the sky, the research queue (the next leads waiting and the most intriguing looked into), the programmes, big targets, fresh fields, supernovae, AAVSO stars, the newest two unread papers on each topic (the rest counted), events, stale feeds, and the candidates seen on more than one night; `--json` gives `ty night`'s | *demo*; fetches weather |
| `ty night` | verdict, clear window (to the end of its last clear hour), darkness, Moon, `recommendation` (the clear spell's plan, as `ty outlook`), `transients` (bright novae, outbursts and unclassified reports from the Transient Name Server), each discovery programme's field and when it is up in darkness (best first), best three now, the night's five best big targets (`best_tonight`: a quarter of the frame or more, objects sharing a frame together, with the share filled, any mosaic and how often imaged), and fresh patrol fields the programmes' frames do not hold (`other_fields`: galaxies 8' or larger, ranked by what a watch adds tonight, with the reasons, whether a reference is kept and any bright supernova in them), each big target and field with `what` it is from the catalogue, AAVSO Target Tool stars this camera can measure (`campaigns`, needs the Target Tool key), and how old each outside feed's data is (`sources`: fresh, cached, stale or unavailable), recent papers on the topics watched (`papers`), and each programme's dated events from papers (`watch`: Tabby's proposed companion's transit windows) | *demo*; fetches weather |
| `ty targets --limit N [--kind K] [--now]` | ranked targets | *demo* |
| `ty target NAME` | where it is now; whether a GoTo is allowed | |
| `ty session [--frames N]` | newest imaging run; frame detail only on request | |
| `ty watch-run [--session FOLDER] [--once]` | nothing while the run is well; a line each time frames stop coming, stop being kept, the share kept halves, the stars dim or come back, and when the run ends, which ends the watch (`runwatch.py`) | `schemas/watch-run.schema.json` (with `--once`). Reads the run's files only; meant to be started as a Monitor so an agent is woken only by its lines |
| `ty agent-report [--days N]` | the decision record summed up: hardware commands and how many came without the person speaking since the last, what each skill and agent ran, what the safety hooks refused (`agentlog.py`, kept in `cache/agent-log.jsonl` by the hooks) | `schemas/agent-report.schema.json`. Redacted: never a token, key or environment value |
| `ty discovery` | tonight's discovery work: every session started in the last 14 hours with its patrol answer, the mosaic being patrolled panel by panel (done, being imaged, to come), Tabby's star, the candidates open (`agent.discovery`; the status page shows the same) | `schemas/discovery.schema.json` |
| `ty emergency-park` | "park it": the run and the guiding stopped, the camera told to warm, the mount sent home, all at once; exit 1 and a phone message when the scope is not parked | moves the mount. Not the night's end: the queue is kept for `ty schedule run`. Starts by itself when the owner's whole message, one to three words, says it is raining and the kit is recorded outside (`.claude/hooks/sky.py`) |
| `ty chattools` (`--missing`, `--try`) | what an ordinary chat may ask of the telescope, what it can't and why; moves nothing |
| `ty nightorder arm\|prepare FILE\|start PLAN\|change PLAN\|pause\|resume\|stop\|park\|status` | a night by its targets, setup to park; `start` runs a whole night, so it moves the telescope, and is refused unless armed. `arm --standing`: every night the kit is recorded out, until `disarm`; `arm --trial`: indoors, one hour, single moves only |
| `ty nightsetup [--until HH:MM]` | the evening's setup, from recorded outside to ready for the first target: does what is still missing, waits out cloud, stops with the reason. `--dry-run` lists what is left | moves the mount and the focuser, cools the camera. Tried on the pretend telescope only |
| `ty existing` | the equipment KStars/Ekos, N.I.N.A. and PHD2 already know on this computer, each installation apart and the profile in use marked | `schemas/existing.schema.json`. Reads their files only: no device opened, nothing changed |
| `ty nina` | what N.I.N.A. on this computer is doing: its equipment, sequence and last picture, by its Advanced API plugin (`docs/development/nina.md`) | `schemas/nina.schema.json`. Only the plugin's calls that read; nothing moved or changed. Not tried with a real N.I.N.A. yet |
| `ty ninanight plan\|start\|run TARGET [--pattern FILE] --hours H`, `run --as-it-is`, `follow`, `stop`, `park` | a night through N.I.N.A., with the person's own sequence as the pattern (`[nina] pattern`), or that sequence itself, unchanged | `schemas/ninanight.schema.json`. **start, run and park move the mount**, and need `[mount] link = "nina"`; run stays to the end; stop is never refused; plan only writes the copy |
| `ty onboard` | how far a rig's first setup has got: installed, site, telescope and camera (the person's word, set by them with what is still the example's, or still the example's), the pixel scale a plate solve measured, mount connected and imaging ready (checked now), a frame and first light by the camera in use, the first moves; each with how it is known, the next step, and the kit the skills go by (camera, whether keeper.py can hold it cold, filter wheel, motor or hand focuser); what is on this computer, not confirmed as theirs (USB devices; `kept_elsewhere`, what `ty existing` reads; `differs`, where the settings here no longer agree with the profile in use), and what they want and how much to explain | `schemas/onboard.schema.json`. Reads files, KStars's own among them, and runs `doctor.py`'s checks (`--no-check` leaves them out). `--confirm STEP` keeps the person's word in `cache/onboard.json` (local_write), as do `--goal`, `--experience` and `--equipment "..."`: only on their word |
| `ty software` | every program and library TelescopeYoke uses, what for, whether it is here and how to get it; `--plan GROUP...` says what the installer would add | `schemas/software.schema.json`. Reads only; `./install.sh --plan --all` is the same through the installer |
| `ty services` | every outside service (weather, satellite, airports, phone, lights): what it adds, whether it covers the site, how it stood when last tried, what is next | `schemas/services.schema.json`. `test [NAME...]` asks for real data and keeps the answer (local_write; `test telegram` sends one message, and only when named). `connect NAME` is typed by the person in their own terminal, and refused without one. No key is ever in the output |
| `ty characterise` | what this rig has had measured about itself and what it has not: frame timing, real exposure, the star size good focus comes to, pointing error on each side, polar error and its repeatability, skyline, and whether a move has been confirmed by the camera | `schemas/characterise.schema.json`. Reads files only. Each item names the command that measures it |
| `ty candidates` | every field's open candidates in one list, the most nights seen first, each with its field | `schemas/candidates.schema.json` (name "every field"). Reads files only |
| `depth.py TARGET [--plant] [--sweep]` | how faint a stack reaches: its zero point against Gaia DR3, the 5-sigma limit on open sky and on each brightness of galaxy glow, and with `--plant` the share of planted stars found at each magnitude; `--sweep` does the same on the first 60 to 600 s of the session's frames | `schemas/depth.schema.json`. Reads the stack and keeps `depth.json` beside a `final.fits` (`NAME-depth.json` beside another stack); fetches Gaia once per field. Not through `ty` |
| `depth.py --model [--predict --fwhm F --sky S --minutes M]` | how depth follows star width, sky and time, fitted to every kept measurement; with `--predict`, how deep a stack under those conditions would reach | `schemas/depth-model.schema.json`. Reads files only |
| `difference.py NEW --reference REF [--plant N]` | what is brighter in NEW than in REF, by proper image subtraction: candidates with a score in units of the local noise and how many fading peaks are as strong; `--plant` adds fake transients and counts those found | `schemas/difference.schema.json`. Reads two stacks, plate-solves both, keeps `candidates.json` and `difference.fits` beside the new one. Candidates are not vetted. Not through `ty` |
| `patrol.py PROGRAMME --plan` | a discovery patrol's readiness (motion lock, reference, focus age, expected depth) and the commands it would run | `schemas/patrol.schema.json`. Moves nothing |
| `patrol.py --analyse SESSION` | depth, subtraction from the reference, vetting, and a short answer with cut-outs of anything unexplained. A stack whose half-found depth is brighter than G 16, or of fewer than 8 frames, is not searched: it could not show an M31 nova, or a cosmic ray would pass for one | Reads the session; keeps `patrol.json` and `patrol-N.png`; asks SkyBoT, VizieR and the Rochester pages |
| `patrol.py --sweep [--all-history] [--dry-run]` | `--analyse` on every session not yet searched whose field has a reference it was not made from: the last 3 days, or every one kept; `--dry-run` only lists them | Same as `--analyse`. `shoot.py` and `restack.py` already start `--analyse` in the background (low priority, `patrol.log`) on each new stack of such a field; the sweep catches what that missed |
| `patrol.py FIELD --characterise CANDIDATE [--dry-run]` | that candidate measured in R (5 min of 16 s) and Ha (10 min of 60 s), kept as `frames/FIELD/characterise-CANDIDATE.json`: evidence only, never a second night or a confirmation, and not a line strength | Moves the mount; `--dry-run` does not |
| `patrol.py TARGET --colour-at RA,DEC [--dry-run]` | a known object at that place (a reported supernova) in B and R, 5 min of 16 s each, kept the same way; colour alone never names its type | Moves the mount; `--dry-run` does not |
| `precision.py SESSION --floor [--faint FROM TO]` | how the scatter of up to 60 stars falls with time averaged, against photons and the air; planted dips when the run is 2.8 h or more. Keeps `precision-floor.json` | Writes in the session |
| `precision.py --budget G HOURS PPM...` | a calculation: how many dips this and larger telescopes would need | Only reads |
| `precision.py --compare FIELD` | which filter has measured that field's transits best, from each session's `precision.json`; weighs filters only on nights they share with one camera: provisional from one night, firm when the same filter wins on two or more | Only reads |
| `lucky.py mineral --mono B.ser G.ser R.ser` | the mineral Moon from one mono camera's three stacked videos, each taken with `lucky.py capture --filter B`, `G` or `R` and refused otherwise, with G for the detail | Only reads the stacks; sends the picture unless `--no-send` |
| `stitch.py NAME [--on HOST] [--again] [--dry-run]` | every night's stacks of a mosaic or one field as one deep picture, by Siril (gradient off each, placed, `-overlap_norm -feather`), the colour camera's stacks as colour under the mono camera's L; stacks are read, never remade. `mosaics/NAME-OSC.fits`, `NAME-L.fits`, `web/NAME-mosaic-OSC.jpg` (the colour, over all it covers) and `-LRGB.jpg` (where both cameras reach), and `web/NAME-mosaic.json` with every session Siril put in, every one left out and why, and the panels each picture covers (Siril's logs: `mosaics/NAME-siril/`). A picture that lost the galaxy's middle or a panel does not replace the last. Nothing new since the last: nothing made, unless `--again`. A session holding a file `not-for-pictures` is left out | Moves nothing. Every patrol queues it when it ends (job `stitch-NAME`, behind the patrol's own stacks); runs where Siril is (`[pictures] host`) |
| `reference.py NAME [--trial \| --make [--from STACK \| --deepest] \| --locate] \| --list` | a field's kept references, each a numbered version with where it came from and how deep it reaches; `--make` keeps, of the deepest three measured stacks within 0.3 mag, the one whose subtractions from the field's other nights leave the fewest candidates (`--trial` says which and why, keeping nothing; `--deepest` skips the trial); `--locate` plate-solves the newest and keeps the solve with its depth record, so `planning/footprint.py` places its frame | `schemas/reference.schema.json`. Writes `reference/NAME/vN.fits` and its record only with `--make`; never replaces a version. `difference.py` uses the newest when not given `--reference` |
| `transits.py [tonight] [--deeper PCT]` and `transits.py measure SESSION --planet NAME`; `transits.py invalidate SESSION --why WORDS` marks a kept conclusion as not standing, the original kept | tonight: known transits whole in the dark here, the ones ExoClock wants timed first, then deepest first, each with ExoClock's priority, its timings lately and the minutes tonight's predicted middle may be out, each star kept by name for `mount.py goto`; measure: the star's light curve from the night's frames and the fitted depth and timing | `schemas/transits.schema.json`. Planets from NASA's Exoplanet Archive, kept a week. Never moves the mount; an ExoClock submission is a person's |
| `photometry.py SESSION [--star NAME] [--new-stars]` | one star measured in every frame taken against fixed comparison stars: level, each point with its error, how far the check stars wandered and moved since other nights, good, doubtful or bad with why, and what it shows: a fade, none, or inconclusive; refused without matching calibration. Moves nothing |
| `variables.py FIELD [--session NAME ...] [--bin N] [--offline]` | light curves of the field's Gaia stars from batches of each night's kept frames; the ones that scatter more than stars as bright, and every star VSX knows, each with a picture of its curve, kept in `frames/FIELD/variables.json` | `schemas/variables.schema.json`. Stacks every frame again in batches: minutes per night. One not in VSX is a candidate for a person, never reported |
| `investigate.py [KIC N \| TIC N]` | one lead from the searches unless named: an unfinished one first (a check unanswered, a day apart, up to three tries, only the failed sources), then the top one by tier (Tabby-like, unusual, routine) and contrast; `--summary` writes docs/research/README.md, the most intriguing looked into: catalogues (SIMBAD, VSX, Villanova's Kepler EBs, Gaia DR3 class and RUWE), the other mission and ZTF, the falsification checks (both fluxes, crowding, a Gaia neighbour bright enough to make the dip, periodic), a verdict (explained, likely explained, artefact, unexplained weak or strong), known to science or not, and whether this telescope can watch it | `schemas/investigate.schema.json`. Report `docs/research/LEAD.md`, record `cache/research/`. Never moves the mount |
| `ty research [--html] [--pull]` | the research that needs no sky: each survey's coverage (Kepler and TESS screens) with failures, the leads waiting and those looked into by verdict, papers not yet read; `--html` writes `web/research.html` for the 8080 server; `--pull` first copies the desktop's research records and reports here | `schemas/research.schema.json`. Reads files only (`--pull`: rsync from the desktop, never deletes) |
| `literature.py [--days N]` | arXiv's newest papers on each topic watched (Tabby's star, novae in M31 and M33, dipping stars, transit timing), asked once a day | `schemas/literature.schema.json`. Reads only; `ty night` lists the last 14 days' as `papers` |
| `archive.py dips STAR`, `archive.py tess STAR`, `archive.py search FILE_OR_IDS` , `archive.py screen --batch N [--report]` and `archive.py tess-screen --batch N [--sector S]` | a star's dips in its Kepler light curve (MAST, kept under `cache/kepler/`), each checked against quarter edges, gaps, spacecraft events, periodicity and the star's own variability; each dip in SAP and PDCSAP, and the long-term trend; tess: the same on TESS sectors, at 30 minutes and at the native 2 minutes; search: many stars, the most Tabby-like first; screen: every star Kepler watched, a batch at a time, carrying on where the last stopped, each star done, failed (retried), unavailable or excluded, with the coverage; tess-screen: a TESS sector's 2-minute stars the same way ([archive](../archive.md)) | `schemas/archive.schema.json`. Never moves the mount |
| `compendium.py fetch`, `compendium.py import FILE`, `compendium.py status` | Gary Imm's Deep Sky Compendium: fetch downloads his free workbook (about 36 MB) from the Google Drive link on garyimm.com/compendium into `cache/` and reads it into `cache/compendium.csv`; import reads a copy downloaded by hand; status says whether it is here, its edition, its ratings, the last import's object rows taken and left out with the reasons (`cache/compendium-import.json`, `schemas/compendium-import.schema.json`), how many matched and were added, the rows that named more than one target, and the date the download link was taken from his page (a script cannot read the page, so a newer edition needs its new link in `compendium.DRIVE_ID`). With it, `ty targets` and `ty target` carry his `rating`, `note` and `palette` (the palette he gives for that kind of nebula, with its filters), `ty target` its `aliases`; the catalogue has his other objects by his names, and his cross-references find them and the catalogue's own (`C49`, `Sh2-275`, `B33`); `tonight.py --kind` and `ty targets --kind` take his subtypes (`merger`, `dark`, `snr`, `polar`) | `--json` envelope. Writes only `cache/`; never moves the mount. The console's Settings screen has the same download as a button |
| `brokers.py [--days N] [--brighter MAG] [--unreported] [--demo]` | new transients from the public alert broker ALeRCE that are bright enough for the rig and up in the dark here tonight, each with its height, brightening or not, and whether the Rochester lists have it, and with a Lasair token what Lasair's Sherlock says it sits on and its absolute magnitude from the galaxy's distance; with `--unreported`, the last 30 days' bright ones on neither list, up here or not | `schemas/brokers.schema.json`. The Transient Name Server is asked with the bot key in `~/.config/telescopeyoke/tns-key` (bot TelescopeYoke_bot); without it, its search link is given. Never moves the mount (`--follow`, below, does). The plain search also names new transients in our own stacks of the 14 days before (`in_our_pictures`) |
| `brokers.py --follow NAME [--minutes N] [--plan] [--dry-run]` | images a transient through the patrol and measures it. NAME is ALeRCE's ID or a TNS name from the evening's list ("AT 2026alft"). `measured` is from this run's own stack only: `mag` and `error` or `limit`, `band`, and `taken` (begun, middle and ended of the kept frames, UTC); null, and `NOT MEASURED` said, when the run gave none (under 8 frames kept, say) | **Moves the mount and uses the camera**, with every check the patrol makes; `--plan` and `--dry-run` move nothing. Refused for one brighter than 12.5, whose frames would saturate: it prints the `./ty shoot` command instead. The figure is provisional; `photometry.py SESSION` gives the one to report. Never yet run on the sky |
| `brokers.py --coverage NAME` | who has already measured a transient (ATLAS, ZTF, Rubin, ASAS-SN, the AAVSO) and the longest waits with no known measurement, from Astro-COLIBRI; takes minutes, and needs a user ID in `~/.config/telescopeyoke/astrocolibri-uid` |
| `brokers.py --watch` | through a night, as a job: each new transient up here once (`NEW TRANSIENT`), and `URGENT` when one is what the night is interrupted for (`docs/charter.md`), also when it becomes so later; wakes the agent |
| `report.py CANDIDATE [--quick]` | everything a report of a new transient needs (position and error, UTC time, magnitude and limit, last non-detection, reference, checks, finding chart north up) and what is still wanting before it is sent | `schemas/report.schema.json`. Keeps `reports/ID/`: report.json, report.txt ready to paste, finding.png. **Never sends anything** |
| `candidates.py NAME [--all] [--dismiss ID --reason LABEL [--note TEXT]] [--reopen ID]` | a field's candidates followed from night to night: each night found, and each night measured at its place and not found. `--dismiss` records a person's judgement that one is not real, with one of the labels a classifier will learn from (noise, hot pixel, edge, bad subtraction, satellite, cosmic ray, bright-star halo, cloud or tree, real star, asteroid, variable star); `--reopen` undoes it | `schemas/candidates.schema.json`. Reads `candidates/NAME.json`, which `patrol.py` keeps; only a dismissal or reopening writes it. Dismiss only on the person's word |
| `history.py [--since DATE]` | what observing really costs, from every night kept: time between frames beyond the exposure (by exposure), gaps between sessions (inferred: GoTo, solves, camera start), long gaps within sessions (inferred), the camera's recorded retries, rejections by cause, the stacked share of accepted frames, and measured depth less the depth model; medians and 10th-90th percentiles with how many each rests on | `schemas/history.schema.json`. Reads files only |
| `ty stats [--since DATE]` (`stats.py`) | the observatory's record in figures: nights (and those that kept nothing), sessions, frames taken and kept, hours kept by target and filter, the longest guided exposure kept, RA and Dec RMS of the guide frames night by night (Dec includes nights it was not guided), the guider's restarts and how many got back to guiding (recorded from 5 December 2026), the patrols' measured depth | `schemas/stats.schema.json`. Reads files only |
| `skylinecheck.py NIGHT` | every frame of a recorded night put under the planner's limit it fell below (clear, inside the measured skyline's margin, at or below the skyline itself, a blocked direction, the lowest altitude), with how many the run kept: frames kept below the skyline say it is too high there, frames kept as well inside the margin as in the clear say the margin cost them | `schemas/skylinecheck.schema.json`. Reads only; the skyline and margin are the person's to change (`horizon.py`) |
| `skylinecheck.py NIGHT --sightings` | where a target went behind something and came back, from its frames' stars, against the measured skyline; kept in `cache/skyline-sightings.json`, whose bearings the next `horizon.py --trace` also looks at (`--only sightings`: those alone) | cloud looks the same, so each is a place to check, never a skyline point |
| `skylineexport.py [--to FOLDER] [--kstars]` | the skyline in use as files (`--kstars`: into KStars too, while it is closed): the planner's limits and the measured line for N.I.N.A., KStars and Cartes du Ciel, and a landscape ZIP for Stellarium | `schemas/skylineexport.schema.json`. Writes only those files |
| `goals.py [FIELD]` | what each programme and planned target (`programmes/targets/`) is for and when it has enough: purpose, timing, minimum, worth-it, desired and stretch levels, a supernova's reference case (docs/observing-plan-spec.md, Phase 2) | `schemas/goals.schema.json`. Reads files only; with `[plan] goals` on, patrol captures run `shoot.py --accepted N --most N` |
| `obligations.py` | what the night owes, each with why and until when (second looks, fields short of their goals, searches not run, interrupted protected windows), with each candidate weighed, refreshed from the books and the last nights' outcomes (Phase 4) | `schemas/obligations.schema.json`. Writes only `cache/obligations.json` |
| `dispatch.py` | which of tonight's queued steps would go next now, until when, and every queued step's reasons (Phase 4); the runner chooses this way with `[plan] dispatch` on, and protected windows (`[plan] windows`, `schedule.py add --protect hard`) keep their start (Phase 3) | `schemas/dispatch.schema.json`. Reads only |
| `instrument.py` | the camera in use and its light path (focal length, scale, field), each filter's calibration and focus offset, the band its variable-star measurements are in, which programmes its science is ready for (ready, reference night, blocked) and the commissioning still owed, first first, each with its command; warnings when a camera's profile leaves out `mono` or `cooled`. `./ty outlook` puts it first as `KIT`, `./ty night` carries it as `instrument`, `./ty capabilities` as `camera.instrument` | `schemas/instrument.schema.json`. Reads files only: never the camera, wheel or mount |
| `bughunt.py lab FOLDER --why TEXT`, `find FOLDER 'PATTERN'`, `check`, `note`, `mark`, `demo` (how a finding could be shown on our kit), `list`, `show`, `stale` | other people's code run in a sealed box, and the ledger of bugs looked for in it (`bug-hunting.md`) | Writes `cache/bug-lab/` and `cache/bug-ledger/`; touches no device |
| `offer.py new`, `test`, `matrix`, `proof`, `check`, `go`, `send NAME -- COMMAND`, `outcome`, `list [--markdown]`, `show` | something offered to another project: what still stops it, and what became of it (`../development/offering-upstream.md`) | `schemas/offer.schema.json`. Writes `cache/offers/`; only `send` reaches outside, once every check has passed |
| `upstream.py rules PROJECT [--keep DIR]`, `search PROJECT TERM... [--file PATH] [--keep FILE]`, `projects` | another project's rules today, and who is already on a fault of theirs (`upstream-submission.md`) | Reads the web; keeps copies under `cache/`; moves nothing |
| `nightreplay.py NIGHT [--policy as-run,current,goals,windows,dispatch] [--runs N] [--stress KIND] [--protect HH:MM] [--calibration chronological\|leave-one-out] [--check]` | a recorded night replayed under a scheduling policy, each measure a spread over the runs, each visit with the share of its sky that was recorded rather than modelled and how its search ended (recorded or modelled). The current policy runs on the running code's own rules (`schedule.prepared`, `patrol.fit`, `room`, `shoot_minutes`, `second_look_put_off`, `shoot.stop_for`); the as-run one is a reconstruction of 3 November's code, labelled so; goals, windows and dispatch are Phases 2, 3 and 4 on the same rules (`shoot.goal_stop`, `windows.choose`, `dispatch.choose`), each visit saying what stopped it and why it fell short. Costs come from earlier nights only, and depth is calibrated only by stacks measured before it. `--check` reports acquisition (each visit at its recorded start) and the whole night (the as-run rules from the start) apart; `--protect` puts a step the person times in the plan and judges it by its first frame; `--stress camera-dead\|flicker\|no-frames\|depth-wrong` makes the night worse one way (docs/observing-plan-spec.md, Phase 5) | `schemas/nightreplay.schema.json`. Reads files only; needs the night's plan in `cache/schedules/`, kept by `schedule.py` from 4 November 2026 |
| `outcome.py SESSION` or `outcome.py --night [DATE]` | what each observation got: frames asked, taken, accepted and stacked, integration, depth, gaps between frames (inferred) and the camera's own recorded retries, rejections, whether it ran, could be searched, was worth it and reached its programme's desired goal (`[goals]` in `programmes/*.toml`), what limited it and the candidates it leaves owed a second look (docs/observing-plan-spec.md, Phase 1) | `schemas/outcome.schema.json`. Reads files only; the patrol keeps `outcome.json` beside each searched session, and the schedule says it after each step |
| `forced.py NAME RA DEC [--difference]` | one place measured in every measured stack of an object: a magnitude, or how faint it must have been; with `--difference`, the light above the field's reference there | `schemas/forced.schema.json`. Reads files and plate-solves; keeps `forced-RA-DEC.json` |
| `vet.py SESSION [--offline] [--no-halves]` | every candidate `difference.py` left, with the evidence for what it is (in both halves of the night, a known asteroid from SkyBoT, a VSX variable, a nova or supernova on the Rochester lists, a Gaia star, light in the reference) and a verdict; only the "unexplained" are worth a person's eyes | `schemas/vet.schema.json`. Keeps `vetted.json`. Asks SkyBoT, VizieR and the Rochester pages unless `--offline`; not the Transient Name Server (needs an account). Not through `ty` |
| `realbogus.py train [--plant N] [--runs N]`, `score SESSION`, `show` | real or bogus: a model of what a new point of light looks like after this pipeline, against what the subtraction leaves behind, trained on stars planted in every subtracted night and on every other peak, tested night by night (the fall in false candidates above 5 sigma, keeping 95% of planted stars), kept in `cache/realbogus.json`; `score` gives each candidate of a night its probability | `schemas/realbogus.schema.json`. `vet.py` adds the probability to each candidate's evidence and clues once a model is trained; it never dismisses anything. Training takes minutes: run it in the background |
| `plant.py NEW --reference REF [--count N]` | fake novae planted in every raw frame of a session and taken through the whole pipeline; the share found at each magnitude is the discovery completeness | `schemas/plant.schema.json`. Writes a planted copy under `frames/NAME-planted/`, deletes its raw frames afterwards, keeps the stack and `plant.json`. A plate solve per frame and a full restack: run it on the desktop. Not through `ty` |
| `ty rigs` | every rig (a telescope with its own settings and files): how its mount is reached, and its newest imaging run | `schemas/rigs.schema.json`. Reads files only. `ty --rig NAME <command>` runs any command for one rig |

| `ty diagnose [WORDS]` | USB, mount, focuser, jobs and both cameras measured (level, sharpness, the brightest spot and its distance from the edge, a frame the same as the last), leads from the two together, and past trips out (those sharing WORDS) | `--no-frames` opens no camera and only reads; otherwise one short frame from each camera nobody holds. `trip "why" --checked "..."` and `found N "what" --cause --helped --avoidable --lesson` keep `cache/trips.jsonl` (local_write); `trips [--open]` lists them |

## Asks the handset (opens the serial port; do not run while another command is driving the mount)

| Command | Returns |
|---|---|
| `ty mount status` | `slewing` / `tracking` / `stopped`, position, pier side |
| `doctor.py --report --probe PORT` | the hardware report, plus what answers on that one port: a handset, a motor board, or nothing. Questions that only read; no `--json`. Only for a port a person has named |

## The skyline (nothing moves, except `horizon.py` without `--show`, `--forget`, `--from-kstars` or `--dry-run`)

| Command | Returns |
|---|---|
| `horizon.py --show` | the measured skyline as points (`az`, `alt`), the same with the margin on (`usable`), where it came from and when |
| `horizon.py --from-kstars [NAME]` | keeps the skyline the person drew in KStars (the one switched on, or the one named) for the planner, as `--show` gives it. KStars is only read; refused where one has been measured here |
| `horizon.py --forget` | throws the measured skyline away |
| `horizon.py --use-aside FILE --checked "WHAT"` | keeps a survey that was set aside (`cache/horizon-SPOT.not-used-TIME.json`) once a person has checked by eye what it doubted; their words are kept with it (`checked_by_eye`); refused without `--checked` |
| `horizon.py --trace --dry-run` | how many bearings, how many are within the limits now, minutes, and whether it would start from a known skyline |

A `--trace` keeps what it has measured after every bearing
(`cache/horizon[-SPOT].partial.json`). If it is cut short (a jam, a stop),
the next `--trace` of the same kind (by day or by night) within 12 hours
carries on from there and does not look at those bearings again; `--fresh` starts over.
| `panorama.py use PICTURE` | finds the skyline in a phone panorama; writes `horizon/skyline.jpg` to look at |
| `panorama.py move ACROSS,DOWN ...` | puts points of that line right |
| `panorama.py mark ACROSS DOWN BEARING HEIGHT` | ties a place in the picture to the compass; `--landmark NAME` takes a remembered landmark's, `--telescope` asks the mount where it points (opens the serial port) |
| `panorama.py also PICTURE`, `unmark N`, `show`, `clear` | a panorama from another height; housekeeping |
| `skysweep.py probe` | a short pan and tilt of the security camera, measured on its pictures (moves the camera, not the mount) |
| `skysweep.py run [--in-place]` | sweeps the security camera, stitches with Hugin, sets the skyline aside |
| `skysweep.py use FILE --checked "..."` | puts a set-aside sweep in use; unseen bearings keep the skyline in use |
| `panorama.py save` | the skyline, kept for the planner; warnings for what the picture did not show |

Places in a picture are shares of it, 0 to 1 across and down, or pixels of
the picture as given. A panorama shows the garden: it is copied to
`horizon/` under the data folder, which git ignores, and never goes in the
repository.

## Planning a move (no hardware needed, nothing moves)

| Command | Returns |
|---|---|
| `ty mount goto NAME --dry-run` | altitude, hour angle, pier side, warnings; or a refusal with a code |
| `ty mount point AZ ALT --dry-run` | the same for a compass bearing |
| `ty mount home\|zenith\|compensate --dry-run` | whether it would move, and what it does |

## The mount's link

`./ty mount link` says how the mount is reached; `./ty mount link handset|wifi|eqdir|alpaca`
changes `[mount] link` in config.toml (backup kept), refused with MOUNT_IN_USE while another
command holds the mount. Swap the lead first; the next command opens the new link, then
`./ty mount status`. Moves nothing.

## Moves the mount (asked for, or part of the night's plan)

`ty mount goto NAME [--solve]`, `point AZ ALT`, `zenith`, `home`, `compensate`.
Without a handset only: `ty mount directions` tips the tube 5° and back and
asks a person which way it went; `ty mount sethome` records the home position
and moves nothing.
`shoot.py --dither N` re-centres every N frames a little off the target (a plate-solved GoTo).
`shoot.py --guide` autoguides (`docs/autoguiding.md`; proven on the sky for 120 s subs: Vega held 10 minutes at RMS 3.45" and round 120 s Eastern Veil frames, 10 November 2026; RA alone kept 12 round 120 s IC 405 frames, 19-20 November, with the Dec drive faulty since its service; 300 s subs not yet): after the first GoTo it starts the guider (or uses one already guiding), turns the Dec creep off while the guider owns Dec, pauses the guider (confirmed) before every GoTo and relocks it after, waits before each frame for two guide frames under 1 guide px (30 s at most, then the frame is marked `GUIDESET` false), and writes `GUIDED`, `GUIDERMS`, `GUIDEMAX`, `GUIDELST` on each frame.

- Lost for 5 minutes stops the run; a fault gets one restart of the guider, a second stops the run; it never carries on unguided.
- The guider it started is stopped at the end and the creep put back.
- With `--dither N` (and `--dither-first`) a guided dither moves the guider's lock, no GoTo: a random way, between half and all of `--dither-size` (default 12", about 8 binned imaging pixels) from where the last re-centre set the lock, never added to the last, at most about 48"; the guider answers once the star has sat within 0.5 guide px of the new lock for two guide frames (50 s at most), and the time it took is printed.
- Refused with `--hold`, `--assist` and `--no-recentre`; exposures stay as given.
- `--guide --ladder [30,60,120,180,300] [--ladder-frames 3] [--filter BAND]` runs the sub-length ladder as blocks of one filter (the wheel's light path), the sensor kept cold between lengths, then judges each length against the shortest (2 of 3 kept and guided to their end, FWHM up no more than 20 %, roundness down no more than 10 %) and keeps the longest that passed with every shorter one (`cache/sub-ladder.json`, named by camera and light path); `./ty ladder [--json]` shows it, and `--guide --exposure ladder` images at it, refused when none is kept or it was made on another light path.
- With subs of 60 s or more, cloud is counted by time: rejected frames in a row covering 320 s, at least 2.
`patrol.py PROGRAMME` images its field with `shoot.py`, whose own first GoTo and plate solve point at it (refused if the mount can't be reached), then
analyses the night; a programme with a mosaic (`m31-panels`) does each panel in turn, in order of
priority, as long as the night allows; a `MOTION_LOCKED` file stops it before anything moves, and `--dry-run` runs
`shoot.py` with its own.
`horizon.py` (with `--trace`, `--daylight`, `--fresh`) slews all over the sky for up to an hour,
looking at each bearing; `--dry-run` says what it would do.
`landmark.py check NAME` turns the mount to the axis readings a landmark was
remembered at and photographs it (`--watch N` keeps looking); `landmark.py
acquire NAME --touched dec` (or `ra`, `none`) looks for a landmark's light from where it was last centred, along the
axis that was worked on only, matching each picture against its map, and centres it; `landmark.py
lash NAME --light` measures the Dec slack on the light (`--rounds 1` one reversal, about 3.5 minutes since
13 December; its first leg ends once three moves in a row follow, `--full-lead-in` for all of them). `landmark.py
oneway NAME --way-dec 1` (or `-1`) pulses Dec one way only on the light: 60" moves until it follows, then guide pulses
in `--pattern nov10` (45 s still, 6 x 0.7 s 4 s apart, `--cycles` times) or `steady` (0.37 s every 10 s), 60 s still,
then `--leg` 60" moves; the motion asked for against moved, added up, kept in cache/dec-lash/ with a plot. `landmark.py
remember NAME` and `list` move nothing. `gearcam.py record --cam reolink NAME --secs N` films with the
security camera, a line every 30 s; `--light` keeps its spotlight on (it switches itself off after 3
minutes); a stop keeps what was filmed. `gearcam.py light ir-auto` puts its night vision back. `polaris.py check` takes ten frames where the telescope is and says whether Polaris is likely to show
by day (sky, Sun, focus); it moves nothing. `polaris.py find` looks around the home position until Polaris is in
view, the part within 1.2° first: the RA axis crosses from 88° one side of home to 88° the other once for each
part. It refuses on an unchecked focus without `--anyway`, waits at a place while the sky there is not blue, tips
the tube a twentieth of a degree twice to see a candidate move with the sky, and brings the star to the middle;
`--record` keeps every look under `polaris-runs/`. `polaris.py align` then tips the tube a tenth of a degree,
turns the RA axis to five readings and back, and gives the polar axis's error roughly; `--watch N` then looks N
more times without moving while the bolts are turned. All take `--dry-run` and `--json`. `polaralign.py` slews about 25° twice and back to measure the polar axis's
error; it checks all three positions against the limits first, and takes
`--dry-run` and `--json`; `--repeat N` does it N times over to find the scatter; `--cross-check` compares it with the last measurement from the other side of the meridian and withholds advice when they disagree by more than 1°. `ty mount findhome` makes the same
slews as `pointing` and works out where home really is, keeping each run under `cache/findhome/` and
refusing places laid out too poorly to tell home apart (`docs/calibration.md`); `ty mount truehome` then
goes there, only on an accepted measurement from the same session and the same recorded home, checks the
axes read within 0.05° of it, and holds; `ty mount findhome --check` then checks the new home on the sky
from four places. `./ty polaralign` sets a home measured before it aside, and says when its own pictures
show home is out (`home_out_at_least_deg`). `ty mount dectest` measures the Dec drive on the main
camera, without the guide camera: two plate solves 30 s apart for the Dec drift, then 12 Dec pulses of
1.5 s at 7.5"/s one way and 12 the other through the motor board, a plate solve after each, the drift
taken off; it says from which pulse each way the tube moves and how far (at most 2' from where it
starts; tracking turned on first; no demo, as it needs real plate solves). `ty mount settime` sets the handset's clock and position and
moves nothing. `ty mount nudge` tips the tube 5° from home and back. `ty mount pointing` slews
to eight hour angles, four each side of the meridian, plate-solving at each, and swings the tube over the pole
once; check it with `--dry-run` first. `camera_test.py --trail` stops the mount following the sky for one
frame and starts it again. Any of these, and `goto --solve` and `horizon.py --trace`, can refuse with
`MOUNT_NOT_MOVING`: the camera's view did not change though the mount said it moved. Do not retry; a person must
look at the mount. `ty mount drift` changes the Dec motor's creep. `ty mount stop` halts
everything and is always allowed. `shoot.py` re-centres the target as it
drifts unless given `--no-recentre`. `focus.py --field` first slews to the
best placed rich star field (the Double Cluster first), or of a short list of bright stars with many round them when none is up, keeping
to the side of the meridian the tube is on when one there is high enough,
and clear of the directions listed as blocked; `--dry-run` names the star.
`starwatch.py STAR` (`tabby`: KIC 8462852) images a watched star through the
patrol and its checks, measures it against the stars round it, keeps each
night in `frames/NAME/starwatch.json` and calls a night 0.03 mag or more
fainter than usual, beyond its scatter, a dip (`schemas/starwatch.schema.json`);
`--plan` moves nothing, `--measure SESSION` and `--history` only read frames
already taken. `--mark SESSION "WHY"` says a kept measurement does not stand:
it stays in the record and enters no usual level, gate, colour or verdict.
A dip is called only when check stars were measured. Only nights of the same camera and filter share a usual level.
`--colour [MINUTES]` (moves the mount; 5 minutes each by default) images it in
B then R and, once each band has three earlier nights, says whether B changed
more than R that night. `--transit-reach` only reads the kept nights and applies `docs/tabby-plan.md`:
the gate on the 183M's L looks outside the windows, then, only if it passes,
each stretch inside them as consistent, excluded or inconclusive. The windows
bound the transit's middle, so each is widened by half its 21 hours. `--hours`
gives the usable hours from here in quarter hours, `--plant` plants the transit
in each baseline look and judges it, and `--export FOLDER` writes the site's
`looks.csv`, `batches.csv` and `manifest.json` locally, sending nothing. Each
night also keeps `check_scatter`, how steady stars of about its brightness
were, and its altitude, which is never exported.
`variables.py FIELD --compare-bands` sets a star's scatter in each kept band
side by side.
Reporting a dip is a person's.

## Uses the camera, not the mount

`snap.py`, `liveview.py`, `focus.py` (without `--field`), `solve.py`, `skywatch.py`,
`skycam.py` (the security camera: it turns that camera, then puts it back), `calibrate.py`, `camera_test.py`, `corners.py`, `shoot.py --no-recentre`.

`corners.py` (or `--file FRAME`, which uses no camera): star width, roundness and stretch direction in the four corners against the middle, at full resolution on the 183M, and which fault the pattern points to: the corrector's 55 mm spacing (all corners alike), tilt (corners unlike) or collimation (the middle too).


`desktopqueue.py add NAME --lane cpu|gpu --cores N --ram GB [--after NAME ...] -- COMMAND` queues a long job on the desktop, `run` works through the queue, and `status` and `report` only read. It runs only what was added to it.

`calibrate.py index` uses no camera: it writes `calibration/INDEX.md`, every camera's newest darks and flats with their settings, frames, dates and whether each flat has its flat-dark. Every calibration run refreshes it; read it before asking for more.

`testmode.py on [--hours 6] [--why TEXT] | off | status` keeps the stream off air, with no YouTube sign-in codes or alerts: run `on` before any indoor or daytime test that takes camera frames. It always ends by itself. `calibrate.py` and `darktest.py` hold it for as long as they run.

`stream.py edit PLAN.json` makes the edited video (`edit.mp4`) beside its plan; the recording is not changed. What the plan holds: the top of `broadcast/recut.py`.
`stream.py film PLAN.json` makes `film.mp4` beside its plan from a film of a test and a session's words; the film is not changed. What the plan holds: the top of `broadcast/filmtalk.py`.
`seccam.py record NAME` films with the security camera and its sound, the laptop's own beside it (`./ty bg ... --kind service`); `status` and `card` only read; `point` and `lights` change that camera and nothing on the telescope.
`hometest.py --film NAME` MOVES THE MOUNT (3 degrees on each axis from home, and back, then parks); `--sim` uses EQMod's pretend mount, `--check` only looks. It writes `plan.json` for `stream.py film`. `voice.py "WORDS"` speaks through the laptop.
`leadtest.py --film NAME` MOVES THE MOUNT too (4 degrees at most), and needs the owner's hands for the mount's switch and its USB lead; same options.

`sessiontest.py sync` (tracking on stars) and `reconnect` (parked) measure a new mount driver. They move nothing, but for some seconds change what the driver reports, or its connection.

`stream.py overwrite RECORDING "WORDS" --with "OTHERS"` finds words of the conversation in a recording and keeps patches beside it for the edit.

`youtube.py upload FILE --details FILE.json` puts a finished recording on the channel, private; `youtube.py details ID --details FILE.json` changes the title, description and tags of one already up; `youtube.py privacy ID public | unlisted | private` changes who sees one. All on the owner's word only.

`stream.py cuts [DATE]` lists what to keep, speed up and cut from a stream's recording, by the clock on the picture; it only reads.

`stream.py conversation this | SESSION-ID | hide | show | off` says which Claude session's conversation the stream shows (docs/streaming.md); run `this` only from the observing session. Alone it only says which.

`darktest.py [--plan]` compares the 183M's darks at +5, 0, -2.5 and -5 °C with the cap on (about 90 minutes): dark signal, noise, hot pixels and amp glow, kept in `cache/darktest/`. It keeps no frames, adds nothing to `calibration/`, and cannot set the cooler below the -5 °C limit unless given `--colder` (the owner's word, 24 November 2026: this test only, down to -10 °C; every other command keeps -5 °C). However it ends the sensor is left cold, so more temperatures are just another run.

`ekosshoot.py --part guided | moves | drift | filters | refocus | meridian | ends | darks | others | tests | night | fault` runs `shoot.py` and the others who want a frame on Ekos's frames, every device pretend, each part 3 to 10 minutes and able to go beside the others.

`indicam.py night` holds the cooled camera for a night on Ekos's frames in place of the keeper: cooled, Ekos opened on it, both held, cooled again after a loss, warmed at the end. `night-end` ends it and returns once it is warm. `./ty schedule end` and `./ty emergency-park` do that themselves. Not tried on the real camera yet.

`indicam.py look | bench [--ekos] [--dry-run] | replug | memory` is the bench check of the cooled camera kept by INDI's driver (cap on,
about 3 hours, nothing moves), with `./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera` running and no keeper. That
service watches the cooler for as long as a camera is on it, whoever is using it, and shuts it off if the sensor runs away
or stops being read; with a fault kept nothing connects the camera or sets a temperature through INDI until
`./ty keeper start --after-fault`. The check ends, warming slowly, if the driver's ramp loses more than 2.5 °C in a minute
or Ekos leaves the camera disconnected or its cooler off: it never cools by steps of its own. `replug` (warm, about a minute, a hand on the
camera's USB lead) passes when INDI takes the camera away with the lead, finds it again by itself, and, connected again by this
command, it has its cooler off and gives a frame. `memory` (about 35 minutes, nobody needed, never aimed more than 10 °C below the room) asks whether the
cooler starts again with the power it had when it was switched off ([why](../development/cooler-plunge.md)). With `--cure`, about 15 minutes: whether a driver that lets that power go first starts gently.

`calibrate.py dark --for-flats L R` makes the flat-darks still missing for the flats the science would use, and `--for-frames PATH` every
dark those frames still need. What is missing, and at what settings, is said by the matcher that calibrates the science
(`stacking.MatchedCalibration`), whatever `config.toml` says now; one already kept is not taken again, a first frame read out
another way is refused, and at the end the matcher is asked again. Not with the keeper running.

After a cooler fault the camera is put right once by itself, whoever had it (the keeper, INDI for a focus, or `indicam.py night` on Ekos's
frames): ten minutes closed, its USB power cut and given back, then a look by the maker's own library (`altair.seen_off`) that must find
the cooler off: nothing drawn, the sensor read at every look and not falling. Only then the slow cooling, with every check as before.
That is for a fault of any kind, and waits for nobody. The schedule waits for it, and no step loses a try; `./ty keeper stop` calls it off. `./ty keeper clear` makes the same
reset and look for one left kept, with no cooling after, before a command that wants the camera through INDI (`ekoscold.py`, `indicam.py`); `./ty keeper start --after-fault` is the two
together. A second fault within 12 hours needs `--because` (what was found and changed); from the third it stays shut for 12 hours, or until somebody has worked on the kit (`--hands`). A
check stopped on purpose, its cooler confirmed off, is no fault ([all that stays shut](safety.md#when-something-fails)).
`keeper start` after a fault another program kept does the same by itself.
No job warms the camera, however it ends ([the cold session](../camera-session.md)): darks and imaging runs start the keeper
if none runs and leave it cold; `./ty keeper stop` ends the session and tells the phone (`--session-goes-on`: more is to come, the
phone is not told). A stopped darks run begun again within 24 hours takes up the frames it had.
`./ty keeper reset` only cuts the closed camera's USB power and gives it back.

`calibrate.py dark|bias|flat` for the 183C is as it always was. For a camera with matched darks (the cooled 183M) it waits for the cooler, keeps each master as a new version never overwriting one, files darks by exposure, gain, offset, binning, readout speed and set temperature and flats by train and filter (its flat-dark is a dark at the flat's exposure), takes no bias, and `calibrate.py badpixels` makes the camera's bad-pixel map from its longest dark without the camera. Science (difference, depth, photometry, transits) refuses a 183M frame or stack whose masters are missing or do not match with `CALIBRATION_MISSING`; such a stack is labelled uncalibrated (`TY_CALIB`, `TY_MISS`, `restack.json` `calibration`) and is a quick look only (`docs/calibration.md`).

`focus.py --check` takes three frames and says the stars' size against the
usual best; it turns nothing. `focus.py --auto` hands the 183M to INDI cold, at the keeper's target
(with a driver other than KStars's newer one the keeper warms it first and cools it after), lets Ekos focus, and hands it back; a focus Ekos does not verify is
FOCUS_UNKNOWN. With `--dry-run` it says the settings Ekos would be given.
Our own sweeps were removed on 18 December 2026.

`focus.py --auto --in-run` is what an imaging run uses to focus again
between frames (`refocus.py`, `docs/focus.md`; only where the camera goes over cold). It is
the same Ekos run; the option only leaves out the check that the tube points
at the sky. Nothing compares the new focus with the old one: Ekos verifies it,
or the imaging run stops. `shoot.py --no-refocus` turns that off for a run.
Plain `focus.py` (and `--hand`, `--field`, `--scene`, `--tones`) is the spoken
aid for a hand on the knob, refused on a rig with a motor focuser unless `--hand`.
The planner's Filter column and `moon_filter` (`filters.for_moon`) say which
filters suit each target under tonight's Moon, as advice: no run's filter
changes because of them.

`myfp2.py serve` is the focuser's INDI server (port 7625), needed before
`focus.py --auto`: `./ty bg myfp2 --kind service -- ./ty myfp2 serve`. `status`
opens the Nano's own port, so only with the server stopped. `build`, `flash`
and `setup` put myFocuserPro2 on a Nano: done once, not troubleshooting.
`ekos.py focus` is the same hand-over and Ekos run as `focus.py --auto`, with Ekos's settings to choose
(`--step`, `--exposure`...), and without keeping the filter's focus. Each hand-over watches the camera's first 20 s on INDI
and keeps them (`cache/indi-connect.json`); a cooler on, or a sensor falling, and the camera is let go. `ekos.py stop` closes the KStars that focuses, whichever command has it; one command has it at a time, and another is refused and told which.

`ekoscapture.py sim` runs an Ekos sequence on simulators, stops it and goes on with it (under a minute);
`bench` does the same on the 183M indoors, cap on, the INDI service running. Neither moves anything.
`ekoscapture.py night` is a pretend night with Ekos the only one to ask for a picture (about 8 minutes): two targets, two filters, cloud, dithers through
a PHD2 of its own, a refocus, a stop, darks, bias and flats, the park. `--part frames`, `moves` or `calibration` runs one part (3 to 5 minutes);
the parts can run side by side. By themselves only: `stops` (every way of stopping), `dropout` (the camera gone and back), `shoot` (`shoot.py` on Ekos's
frames) and `steady` (the long cold hold's frames, short). It can reach no real device.

`ekosscheduler.py write [FOLDER]` writes the queued imaging steps of our schedule as Ekos's own schedule and sequence files, and says which steps stay
ours and why; nothing is given to Ekos. `ekosscheduler.py sim --part science`, `cloud` or `faults` runs a pretend night by Ekos's Scheduler (10 to 20
minutes a part; they can run side by side). `--part reconnect` asks what KStars does by itself about a lost camera or focuser: with
`KSTARS_APP=~/kstars-dev/app-reconnect` in front, on the KStars we changed for it. It can reach no real device. In a fresh checkout `ekoscapture.py sim` comes first, once: it makes the pretend
KStars's profile.
`ekoscold.py bench` runs a list by Ekos's Scheduler on the 183M cold, indoors, cap on (C9 in `docs/development/ekos-sky-test.md`): the camera lost twice on
the KStars in use and twice on the one we changed, cooled again each time, warmed at the end; `--kstars installed` or `changed` runs one alone,
`--dry-run` says what it would do. It cools the camera, cuts its USB power and turns the wheel; no mount or focuser is in its profile. It needs the INDI
service up with the camera and no keeper. `ekoscold.py sim` is the same on simulators (about 10 minutes a KStars; alone, each can run beside the other).
`ekoscold.py look FOLDER` opens the good pictures of a run that has ended (whole, not blank, no two alike) and counts them after each loss; it only reads.
`ekoscold.py starts` starts the cooler `--times` times as a night does, the USB power cut before each, and keeps every half second; `--exposing` takes pictures meanwhile; `--at-once` asks for the target as the camera connects, before its first reading, and passes only if nothing went to the cooler until there was one; `--heat MIN` takes them for so long before each, the cooler off, so the sensor begins warmer than it settles. Hardware: the camera only.
`ekoscold.py wheel` cuts the filter wheel's USB power (the camera's and the focuser's with it) standing, turning and for 30 s, and says whether its INDI driver gets it back to its filter; `--wheel-driver FILE` tries another build, there and in `bench`. Before that every place both ways and a minute standing, the wheel's answers timed. About 6 minutes, no cooling.
`ekoscold.py hand` is the wheel's driver with someone beside it, told aloud what to do: it turns to every place, stays quiet as it is connected, and its USB lead is pulled twice. For what INDI asks a person to see and hear; `--wheel-driver FILE` names the build. About 5 minutes, no cooling.
`ekoscold.py firstturn` says what the wheel answers, half second by half second, as its power comes back with no driver asking it for a filter. About 2 minutes.
`ekosscheduler.py night FOLDER` runs that night on the real telescope, until its targets are done or dark ends (S10 in `docs/development/ekos-sky-test.md`).
`write FOLDER` makes the folder from the schedule's imaging steps; `--target M33 --frames L:10,Ha:5 --exposure 60 --guide` is one target without it. It needs the
mount's server and the focuser's up, the camera held, and EQMod on the build that has our limits in it: it reads them back and refuses without. It moves the mount,
focuser and wheel, and never cools, parks or stops for weather; the mount is left standing. `--dry-run` says which targets fit and what is missing, moving nothing.
Start it as a step of the night's schedule (`schedule.py add`), so the night's end stops it before the park. `sim --part kit` is the same on simulators, across the meridian.
`ekosscheduler.py stop FOLDER` stops that night for good: Ekos now, and every session after, until `clear FOLDER`, which starts nothing.

`ekossim.py seal` tries whether a pretend run can end or reach anything outside it (20 seconds, throwaway programs, no KStars); `ekossim.py focus`
runs the real session's own code, a whole autofocus with it, on simulators (about 2 minutes). Neither uses a real device.
`ekospolar.py sim [--west 24 --low 15]` tries Ekos's polar alignment on simulators (about 2 minutes;
it fetches 85 MB of star indexes the first time). It moves nothing and can reach no real device.

`ekosmount.py goto TARGET` has Ekos slew to a target and centre it by its own pictures. It moves the mount; the
altitude, hour-angle, Sun and skyline limits are checked here before the camera changes hands, and the motion lock
all the way. A narrowband filter is changed for L while it centres, then put back. Ekos corrects by a second slew, never by a sync, so the home EQMod holds is not moved. `--sim` tries it, with
several targets, and compares where the pretend tube really ended. What Ekos said is in `last-goto.json`.

`ekosmount.py focus` has Ekos say how large the stars are as they are focused: the main camera (handed over and back), or with
`--guide` the guide scope's; `--sweep` moves the motor focuser out, in through focus and back to where it was, and passes only if the numbers fall and rise, the smallest is where Ekos's own focus of the last three hours landed, and every place has its picture. It does not slew.

`ekosmount.py bolts` and `ekosmount.py home` run our own KStars's bolt guide and True home on the real mount
and camera: both move the mount, and `home` changes where it counts from. `--sim` tries either on a pretend
mount, camera and sky, and can reach no real device. With the camera held for the night (`./ty indicam night`) the camera and its cooler are left to that hold: its
KStars closes, ours runs, and the command ends once the night's is open again (about a minute more); it refuses while Ekos is taking pictures. `--sim --held` tries just that. `bolts --learn` runs the guide's learning program first;
while it runs, `turned` says a turn is made, `voice` and `quiet` switch the spoken numbers, `learn` learns again:
these four move nothing themselves. In a build that is a piece as it would be sent (`KSTARS_APP=~/kstars-dev/app-bolts-next`), which has no
such orders, the person presses the guide's own Learn my mount and I have turned it. `--still MINUTES` leaves the bolts alone first, then a minute more with the mount not tracking (it stops and
starts tracking itself), and the figures must stay within 1' and cover the whole time, or the run stops before anything is learned; with `--hands-off` it ends there, silent and with nothing learned (the drift test; without `--still` the measurement alone, kept in `cache/polar.json`; never `--learn`); `--fresh` puts aside what is known of the mount, and back if nothing new was learned. It passes by Ekos's own figures: both pairs learned in this run
(with `--learn`), a turn by amount on each within a quarter of what was said, 3' in all at the end. The voice has a line of its own. Every run is kept
in `cache/ekosmount/bolt-runs/`. A picture that does not solve (cloud) is waited for by our KStars for about 3.5 minutes, the others kept; then the three begin again, until
`--minutes`. `home --window` is for a KStars without our commands: a person presses True Home and Start, and it is
followed from there; with `--sim` it presses them itself on a display nobody sees, stops it once, starts it again and keeps
pictures in `cache/ekosmount-sim*/pictures/`. `home --put-out RA DEC` (degrees, at most 1)
first drives off home and sets it there, wrong on purpose, for True home to find; it needs a `findhome` still in force. Ekos and the guide open full size. `bolts --sim --cloud 70` tries that wait. `home --sim --cloud 60` clouds its fourth place on: it has to go back to what was hidden and leave none out.
Leave `--step` at its 30°: shorter turns measure worse. What is proven: `docs/development/bolt-guide.md`.

`focuser.py test` and `move` turn the focuser's motor, never the mount.
**`focuser.py flash` replaces myFocuserPro2 with TelescopeYoke's retired
firmware**, after which Ekos cannot focus: never to mend a fault, only on the
owner's word. See `docs/focuser.md`.

`camera_setup.py` gets the camera ready and is safe to run at any time: it
checks the camera is plugged in and has a driver, copies Altair's library
files out of their SDK zip into `vendor/altair/` if they are missing, and
takes one short test frame. `--check` copies nothing and takes no frame.
`--json` gives each step as `{step, status, message}` with `ready` and, when
not ready, `next`: the one thing the person has to do.

## Reaches outside (a person must have asked, or set it up to)

| Command | Returns | Notes |
|---|---|---|
| `notify.py --test` or `notify.py TEXT` | a message to the person's phone by their Telegram bot (`[telegram]` token and chat in config.toml, or TY_TELEGRAM_TOKEN and TY_TELEGRAM_CHAT); the patrol calls it itself | `schemas/notify.schema.json`. Nothing is sent without a bot set up, from the tests, or in the demo |

## Output rules

- With `--json`, stdout holds exactly one JSON document; anything else is on stderr.
- Exit code 0 means `ok: true`.
- Human-readable output may change freely; the JSON only changes with `schema_version`.

`./ty schedule coming-in HH:MM "why"` (or `all-night`) keeps when the person will bring the scope in tonight: with a time, `schedule.py end` takes no dawn flats and warms the camera at once.

`./ty schedule end` is the whole night end, in any state (bagged, in or unplugged too): stop, warm, park when the mount is connected, stop the watches (all of them once the kit is bagged or in), then queue what follows (`./ty nightafter`: pictures, stacks, search, scores, backup, the diary owed). `./ty kitwatch --in` runs it for a night nobody ended, and the guard finishes any night recorded as ended.

Tonight's plan is `./ty schedule` (on the console, run in order by `./ty schedule run`). It changes while it runs: `./ty schedule next` ends the running step gracefully, `skip N`, `move N POS` and `add ... --at POS` reshape what is queued, with no restart. A step whose target is behind something at its start, middle or end, or is checked with no skyline measured, has a "!" line under it, and `./ty schedule fill` offers the discovery programme that fills a lost step, as one command. Why: [`docs/flexible-plans.md`](../flexible-plans.md).

Whether the storage is ready for a night is `./ty storage --ready`, which the hourly mover sees to by itself (`docs/storage.md`). Room on the disk is `./ty storage` (free space here and on the storage disk set as `[storage] archive`); `--tidy` moves Moon videos whose pictures are made there, leaving links. `./ty moon` and each schedule step do it by themselves when the laptop has under 20 GB free, and `./ty schedule` warns when it is that low. `--processed` does the same for sessions already stacked, unless the camera or mount is in use; `--processed --install` runs it hourly (`ty-archive.timer`).

Only one command at a time can have the main camera (`cameralock.py`, the lock in `cache/camera.lock`): a second is refused with `CAMERA_BUSY`, naming the process that has it and its command line. The lock goes when that command ends, however it ends. A plain `kill` of a command using the camera ends it as Ctrl-C does, so the camera is closed (and the mount stopped) on the way out.

More than one camera (`docs/mono-upgrade.md`, item 0): each camera is a profile, `[cameras.NAME]` in config.toml, and the old single `[camera]` table is the `183c` profile, so a config.toml written before works unchanged.

- Each light path is a train, `[trains.NAME]` (its camera, corrector factor, filter wheel or not, flats' `setup`); the effective focal length is `[scope] focal_length_mm` times the corrector factor (`config.focal_length`), and every plate-solve field, framing and pixel scale (focus, polar alignment, landmark, moon, the console's framing, the agent's figures) uses it with the camera in use's sensor: 750 mm with the 183C, 675 mm with the 183M behind the corrector.
- The camera in use is the one Altair's library finds plugged in, matched to a profile by `model` (part of its reported name, the profile's own name when left out) or `serial`; one that matches none is refused with what was found, and a camera other than the one a command started with is remembered (`cache/camera-in-use.json`) and that command refused, to be run again.
- `./ty --camera NAME ...` (`TY_CAMERA`) or `[imaging] camera` chooses when both are plugged in.
- Every frame says `INSTRUME` (the profile), `TELESCOP` (the train), `FOCALLEN` and `TY_MODEL`, and stacking refuses frames from more than one camera or focal length.
- Each camera keeps its darks and flats, focus readings, readout and lost-frame records and patrol references under `DATA/NAME/`; the 183C's stay where they always were until `./ty cameras move-183c --go` moves them under `183c/` once (without `--go` it only says what would move).
- `./ty cameras` lists the profiles and trains and which is in use and why.
- A mono camera (told from the library: raw format `YYYY` or its MONO flag) gives frames with no `BAYERPAT` and `TY_MONO`; the raw frame kept is the full sensor, as the 183C's mosaics are, and stacking and searching work on it in 2x2 blocks, or at full resolution with `[imaging] processing_scale = 1` (mono only; a colour frame's 2x2 cell is its colour pixel).
- A camera with a cooler (the library's TEC flag) is taken down to its profile's `tec_target` (never below -5 °C, refused below) when the keeper opens it, slowly: the set point starts 0.5 °C below the sensor's own temperature and steps 0.5 °C every 30 s (1 °C a minute, about 20 minutes from a warm sensor), never one jump that could frost the window, and a camera opened again with its sensor near the target (a re-centre, a jam) is there in a step or two; every frame says `CCD-TEMP`, `SET-TEMP`, the cooler's voltage and share of its most (`TY_TECV`, `TY_TECP`, from the library's TEC voltage reading) and `TY_ONTGT`, false for a frame more than 0.5 °C off the target (kept, and flagged).
- An imaging run keeps no frames until the ramp is done and the sensor is within 1 °C (up to 15 minutes after the ramp); a cooler at full power whose sensor has stopped getting colder stops the run and says so, and so does a cooler that will not take its target (or reads back a different one) or a sensor whose temperature cannot be read, when the camera opens or while the run waits.
- When the cold session ends (`docs/camera-session.md`; never at a run's end, except on Windows, where each run cools for itself), the target is stepped up 3 °C a minute towards the sensor's temperature before cooling, until the cooler draws nothing and the sensor is no warmer, for at most 10 minutes, then the cooler is turned off regardless and read back as off ([when it is done](../camera-session.md#when-a-warm-up-is-done)); a warm-up that fails never hides the error that ended the run.
- A camera without a cooler (the 183C) does none of this.

The guide camera (Altair GPCAM MT9M034M, USB `16d0:0b2a`) is `./ty guidecam`: with no action it finds and opens it; `snap --exposure S [--gain G] [--count N]` keeps frames under `frames/guide/` (never on the status page); `install` fetches the library it needs.

- It does not guide: PHD2 is the only guider since 22 December 2026 (`./ty phd2`, `docs/autoguiding.md`). `guide`, `calibrate`, `dectest`, `pulse`, `status` and `tell` are gone.
- This early GPCAM is opened only by the oaCapture project's libaltaircamlegacy 1.24 (in `vendor/altair-legacy/`): Altair's and ToupTek's current libraries, on Linux or Windows, do not list it (tested 2 November 2026). Through INDI, and so for PHD2, it needs the shim in `indi/altair-legacy/`.
- `star [--count 30] [--exposure 2]` finds a guide star and follows it with no corrections, saying how much it wanders; `focus` says the star's size aloud for focusing the guide scope by hand; `align` says where the guide scope points against the main camera; `wheeltest` runs it beside the filter wheel. None of them moves the mount.
- `probe [--exposures ...] [--trigger] [--speed N]` says when frames arrive at each exposure (full-size frames stall at guiding exposures through the legacy library: `docs/guide-camera-fault.md`).
- Every command that opens the guide camera takes its kernel lock (`cache/guide.lock`, held until the camera is closed; `cache/guide.pid` says who), so a second refuses while one runs.

The Starlight Xpress USB filter wheel (HID `1278:0920`) is `./ty sxwheel`: `status` only asks (the filter in the path and the wheel's size); `timing` turns it to 4 and to 1 and says how long each answer took; `move NAME|NUMBER [--timeout S]` turns it the shorter way and waits until it is there. Names come from `[filterwheel] filters`, blank by default: the positions go by number until someone has run `move 1`, looked, and named them. A wheel still making its power-up turn reports no filters and is waited for. When the train has the wheel in it (`filterwheel = true`), each imaging frame says the position the wheel itself confirmed each time the camera opens (`FILTPOS`, and `FILTER` its name, or `position N`); a wheel that does not answer, is turning or is still on its power-up turn stops the run before a frame is kept (`FILTER_NOT_CONFIRMED`), never a frame unlabelled or with a guessed filter. A train without it (the 183C's) never asks. It needs `python3-hid` and the udev rule `./install.sh` writes.

Filters in the plan (`filters.py`, `docs/mono-upgrade.md` items 5 and 6), on a light path with the wheel only: `./ty shoot TARGET --filter NAME` takes the whole run in one filter; without `--filter` it is the target's goals' filter (`[goals] filter` in its programme or planned target, `filter` in `./ty goals --json`), L when they name none.

- Before the first frame, with the camera closed, the change is one transaction: the focus move is worked out from the filters' offsets from L (one with no usable offset stops the step with `REFOCUS_NEEDED` before the wheel turns), the wheel turns and is read back (`FILTER_NOT_CONFIRMED` if it is not there), the focuser moves by the difference (the last move inward), and it settles 2 s; each time the camera opens the wheel must confirm that same position.
- After a change, the first kept frame's star width is checked against the last run in L, and more than `[filterwheel] size_tolerance` (1.25) times wider stops the run with `REFOCUS_NEEDED`.
- A run in L keeps its star width for that check.
- `--filter` on a light path without the wheel (the 183C's) is refused; with nothing said, the 183C runs as it always has.
- `./ty schedule add LABEL MINUTES --filters L:10,R:5,G:5,B:5 -- ./ty shoot TARGET` adds one step per filter (its own run and stack), minutes in proportion to frames; refused for a `--protect hard` window, which keeps one filter for its whole time.
- Offsets are kept by parfocal set (`[filterwheel] sets`, by default `L,R,G,B;SII,Ha,OIII`): none within a set, one from L's set to each other set.
- Offsets kept in `cache/filter-focus-TRAIN.json` under the camera's folder are applied. **New ones cannot be added yet:** our measuring went with our focusing engines (18 December 2026), and offsets Ekos measures stay in Ekos's own database, which nothing here reads. Until that is joined up, a filter with no usable offset is focused in its own right.
- An offset is used only when measured on at least three different nights (each night counted once) whose spread is within `[filterwheel] offset_tolerance` (16 half-steps, provisional until the focuser's steps per mm are measured); otherwise a change between sets needs its own focus (`./ty focus --auto`).
- A verified `./ty focus --auto` on a light path with the wheel records the filter the wheel confirms as the one the drawtube is focused for, which clears an unknown focus. A run that moved the focuser without verifying focus or returning it, or a wheel that confirms no filter, marks the focus unknown, and changes of filter are refused until a focus is verified.

Bands (item 8): a filtered stack (the 183M's) says its camera and filter (`INSTRUME`, `FILTER` in `final.fits`), and its magnitudes are instrumental, named for what took them: `L (Optolong), 183M` (makers from `[filterwheel] makers`), never Gaia G or V. `depth.py` names the band with the colour term it fitted against Gaia G from comparison stars of different colours (`band`, `band_key`), or says there were too few. References are kept per camera and, for a filtered camera, per band (`reference/M31/L/`); `difference.py` takes the new stack's band's reference and refuses a pair from two cameras or two bands, and every candidate's `mag` carries `mag_error` (the aperture's noise in both stacks and the zero point's). `forced.py` gives each filtered measurement its own `band`. `transits.py measure` records the target's comparison `ensemble` (up to 8 stars within 1.5 G and 0.5 BP-RP) and measures a filtered night against it, in its own band. The 183C's unfiltered wording and results are as before.
