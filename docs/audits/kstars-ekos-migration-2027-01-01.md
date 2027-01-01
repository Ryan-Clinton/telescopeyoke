# TelescopeYoke – KStars/Ekos migration audit

> Record. ChatGPT's review of 1 January 2027, saved as the owner pasted it. The wording is ChatGPT's; only the tables and headings, flattened
> by the paste, were laid out again. Its points have not been judged or applied here, and its percentages and ratings are its own estimates.
> What is proven is [validation.md](../validation.md); where each contribution stands is [INDI](../development/offering-to-indi.md) and
> [KStars](../development/offering-to-kstars.md); the plan is the [roadmap](../roadmap.md).

Assessment as of 1 January 2027

I've read the current GitHub roadmap, validation records, overnight imaging results, outstanding test plan, recent commits and the separate KStars and INDI contribution records. I've also checked the three submitted INDI pull requests directly.

My overall verdict is that the migration is approaching its final hardware-validation stage, but the amount of upstream engineering that has come out of it is arguably more impressive than the migration itself.

You haven't simply connected TelescopeYoke to KStars. You've exercised KStars and INDI in ways that have exposed genuine defects in equipment control, recovery, scheduling and scientific data integrity.

## 1. Overall migration progress

| Part | Progress | State |
|---|---|---|
| Ekos integration interface | 100% | Complete |
| PHD2 guiding integration | 100% | In use |
| Ekos autofocus | 95% | In use; in-run refocus owed |
| INDI camera ownership | 85% | Cold imaging proven; final driver testing |
| Ekos Capture | 85% | Real sky partly proven |
| Mount control and safety | 75% | Final hardware checks owed |
| Ekos polar alignment | 80% | Real sky proven once |
| Ekos Scheduler | 80% | Implementation and simulation complete |
| Removal of superseded hardware code | 25% | Awaits production switchover |

My engineering estimates, not measured completion statistics or percentages taken from the repository.

I'd put the overall telescope-control migration at approximately 80–85% complete.

The remaining work is predominantly proving the implementation on real equipment, rather than writing major new functionality.

### What last night added

The detailed records show several important successes:

- Centring using Ekos frames, within 0.2 arcminutes.
- Ekos autofocus achieving HFR 1.53, against the usual 1.92.
- Guided and dithered imaging.
- L–Ha–L filter changes with focus offsets.
- Stopping an imaging run and handing the camera back correctly.
- Ten guided exposures of M106 at −5°C, automatically matched to the correct master dark.
- Physical meridian flips and successful subsequent centring, although guiding failed to settle.

Since then, the entire imaging workflow and Scheduler meridian flip have passed on simulators incorporating your mount's RA backlash.

Sources: Overnight imaging results · Validation · Roadmap

## 2. Upstream contributions already submitted

| | Number | |
|---|---|---|
| Merged | 2 | INDI requests |
| Awaiting review | 3 | Code and documentation requests |
| Total submitted | 5 | Across both projects |

| Contribution | Destination | Status |
|---|---|---|
| Mount resumes tracking after being told to stop during a guide pulse | INDI | Merged #1455 |
| EQMod automated test timing fixes | INDI | Merged #1456 |
| Overlapping guide pulses and stale pulses following reconnection | INDI | Open #1460 |
| Spoken polar alignment and manual focusing | KStars | Reported open !1935 |
| Spoken alignment and focusing manual | KStars documentation | Reported open !38 |

I independently confirmed both INDI merges and the open status of #1460. KDE's live pages were inaccessible during this audit, so those two statuses come from your repository's latest contribution records.

One immediate housekeeping job: INDI merged its own related change #1458 on 31 December. Your #1460 needs its driver version bumped to 1.10. That update is already prepared but hasn't been pushed to the request.

## 3. KStars contributions not yet submitted

These are the findings and features I believe belong in KStars itself.

| Contribution | Evidence | Submission status |
|---|---|---|
| Scheduler reconnecting lost devices and resuming imaging | Simulators and real cold camera | Near ready |
| Scheduler connection retry limit not being respected | Reproduced and fixed with reconnect work | Near ready |
| Polar alignment correction triangle drawn incorrectly in southern hemisphere | Full build, 259 tests and simulator | Near ready |
| Polar correction timeout ignored after failed plate solves | Reproduced and fixed | Final checks |
| Polar alignment continuing to move the mount after Stop | Regression test written | Final checks |
| True Home from plate solving | Four real telescope runs, worst error 0.04° | Driver dependency |
| Refocus waits for passing cloud | Automated and simulator tests | Sky test owed |
| Frames without sufficient stars automatically retaken | Automated and simulator tests | Sky test owed |
| Drift compensation during polar alignment | Simulator validated | Sky test owed |
| Learned polar alignment bolt adjustments | Simulator validated | On hold |

### My strongest recommendation: Scheduler recovery

This is potentially your most valuable KStars contribution so far.

The evidence is particularly strong:

Device loss during an Ekos imaging schedule

| Set-up | Recovery | Result |
|---|---|---|
| Unmodified KStars, simulator | 120+ s | Camera not reconnected during the test. |
| Your modified KStars | 4 s | Camera reconnected; all seven frames delivered. |
| Real cooled camera, INDI disconnection | 5 s | Imaging resumed with the camera cold. |
| Real cooled camera, USB power interruption | 12 s | Imaging resumed with the camera cold. |

These were individual hardware recovery events, not statistical averages.

The full KStars test suite was also completed: 125 of 135 test programs passed, with the remaining ten showing failures on the unmodified baseline too.

This changes how reliably an unattended KStars observatory can operate. It isn't just something TelescopeYoke needs.

I would prioritise getting this submitted.

Detailed KStars contribution records

## 4. INDI contributions not yet submitted

There is considerably more work here than is apparent from the headline README.

| Contribution | Current position | My recommendation |
|---|---|---|
| Altair cooler initialisation and retained cooling power | Written; earlier hardware tests passed, latest candidate needs validation | Submit after final tests |
| Invalid camera temperature readings treated as zero | Fixed within cooler work | Include in cooler submission |
| Camera USB disconnection and recovery | Written; latest regression fixed on simulators | Submit separately |
| FITS readout speed and temperature setpoint | Demonstrated on real images, including dark matching | Submit separately |
| Camera permissions incorrectly reported as successful connection | Fix written and tested | Separate submission |
| INDI core temperature ramp logic | Fix written | Independently assess and submit remaining valid core fixes |
| Starlight Xpress filter wheel recovery | Final candidate passed real wheel tests | Finish witnessed test and submit |
| INDI Inbuilt alignment plugin | Reproduced and fixed on simulator | Submit after final review |
| EQMod "This is home" property | Demonstrated on real mount | Submit; needed by True Home |
| Hour-angle mount safety limits | Simulator validated | Discuss with maintainers, then submit |
| Sun proximity limits | Simulator validated | Discuss with maintainers, then submit |
| Weather Watcher accepting stale data | Written and tested | Submit independently |
| Hardware homing interrupted by another instruction | Fake-controller reproduction | Submit bug report |

The Altair changes are especially significant because the shared indi-toupbase driver serves 11 camera brands, not just your 183M. That does not mean every brand experiences the fault, but the corrected code potentially benefits a considerably wider audience.

There is an important caveat: the newer camera driver exposed a double-open fault on your real camera at 05:42 this morning. The fix has passed simulated tests but still requires hardware validation. I would not send an earlier, superseded candidate simply to get a pull request opened.

Detailed INDI contribution records

## 5. Further upstream discoveries that could be overlooked

These are items buried in the technical records that I would want explicitly tracked.

### INDI FITS exposure metadata race

High priority – scientific data integrity

When a camera has both an imaging sensor and guiding sensor, INDI can incorrectly write the guiding exposure time into an imaging frame's FITS header.

Your test found three of 58 science frames with a header claiming a one-second exposure when the actual exposures were four or eight seconds.

That can cause incorrect dark-frame matching and scientific calibration.

- Reproduced on INDI's CCD Simulator.
- Cause identified in INDI core's concurrent exposure handling.
- No fix started according to the record.
- Not submitted.

This deserves a dedicated regression test and upstream fix. It does not require your real telescope or clear skies.

### EQMod RA backlash handling

Real problem; proposed fix simulator validated

Last night's meridian problems revealed an issue with the handling of direction changes and existing backlash compensation.

The latest driver work ensures EQMod remembers the direction of the previous GoTo so that its backlash setting can operate correctly.

That should be assessed for upstream submission after the real-mount test.

Your particular mount's measured backlash is equipment-specific. The generic driver logic correcting how backlash compensation is applied is the upstream candidate.

### INDI HID device release

Found, not fixed upstream

INDI's HID library can leave the filter wheel detached from its kernel driver after an INDI driver exits.

Your local software now works around the problem. INDI's HID library and driver shutdown behaviour deserve investigation and potentially separate fixes.

### MyFocuserPro2 reconnection

Investigate upstream ownership

The focuser disconnected from USB, returned under another device name and its driver continued reporting it as connected.

TelescopeYoke now detects this and reconnects it, successfully tested on the real focuser.

I would establish whether this originates in the individual focuser driver or INDI core. If the original driver incorrectly reports its connection, that should be fixed upstream rather than relying permanently on TelescopeYoke's workaround.

### KStars interfaces for external automation

Two useful improvements have been identified but not written:

- Polar alignment control exposed through D-Bus.
- Machine-readable reasons why a capture sequence ended, rather than interpreting English log messages to distinguish autofocus failure from deliberate Stop.

Both would make external observatory automation cleaner for developers beyond TelescopeYoke.

I would open these as feature proposals after checking for existing requests.

### KStars synchronising after a refused slew

The True Home review found that Align could attempt to synchronise the mount to its last solution after a slew was refused.

A local correction has been made.

I would investigate splitting this into its own bug fix and regression test rather than having it disappear inside the larger True Home submission.

## 6. What should remain TelescopeYoke functionality?

Not everything discovered during migration needs to be pushed upstream.

| Functionality | Natural home |
|---|---|
| AI conversation and interpretation | TelescopeYoke |
| Intelligent target selection and prioritisation | TelescopeYoke |
| Scientific research programmes | TelescopeYoke |
| Supernova detection and transient searches | TelescopeYoke |
| SkyCam intelligence and weather forecasting | TelescopeYoke |
| Observatory-wide recovery orchestration | TelescopeYoke |
| Smart plug integration | TelescopeYoke |
| Observatory-specific image acceptance policy | TelescopeYoke |
| Generic hardware connection recovery | INDI / KStars |
| Generic mount safety constraints | INDI / KStars |
| Camera driver correctness | INDI |
| Capture and scheduling execution | Ekos |

Your proposed Shelly integration fits this philosophy perfectly. TelescopeYoke decides that the observatory requires a recovery operation; the underlying software remains responsible for operating its equipment correctly.

## 7. What I would do now

I would run two independent workstreams instead of making upstream submissions wait for the overall migration.

### Workstream A — Finish the migration

1. Complete the indoor mount safety and final camera checks.
2. Prove RA backlash compensation on the real mount.
3. Demonstrate automatic refocus during cold imaging.
4. Complete guided imaging through a meridian flip.
5. Run the real Ekos Scheduler imaging step.
6. Run a full observing night and remove superseded hardware-control code.

### Workstream B — Upstream contributions

1. Update the existing INDI #1460 request.
2. Finalise the Scheduler reconnection submission.
3. Submit the southern polar correction triangle fix.
4. Finalise the two polar alignment stopping and timeout fixes.
5. Submit the INDI Inbuilt alignment plugin fix.
6. Finish the filter wheel submission and Weather Watcher fix.
7. Fix the FITS exposure metadata race.
8. Submit the camera changes once the final candidate is proven.

There is absolutely no reason for the small, independently tested upstream fixes to wait until you've completed the migration.

The broader collection of 14 bugs found by your dedicated astronomy bug hunter should remain a separate contribution backlog. I haven't independently re-audited that entire collection here.

## 8. Would KStars developers be impressed?

I think increasingly so.

The strongest argument isn't that TelescopeYoke is an AI wrapper. It's that making it a wrapper has resulted in better underlying astronomy software:

- Two accepted INDI contributions.
- Real hardware fault reproductions.
- Improvements to unattended Scheduler recovery.
- Driver fixes covering several equipment categories.
- Regression tests for genuine defects.
- Scientific FITS metadata improvements.
- New accessibility features.
- A tested approach to integrating external observatory automation through Ekos.

What still lets the project down slightly is that the amount of work sitting in private review repositories is much greater than the amount actually reaching upstream developers.

I would now put some effort into converting that backlog into properly scoped submissions. Not another round of expanding the features or inventing extra tests where the agreed evidence is already sufficient.

## Overall assessment

| Area | My assessment |
|---|---|
| Migration architecture | 9/10 |
| Integration implementation | 9/10 |
| Simulator validation | 9/10 |
| Real equipment validation | 8/10 |
| Upstream engineering quality | 9/10 |
| Upstream submission progress | 5/10 |
| Production switchover | Not yet complete |

These are my qualitative ratings based on the repository evidence, not the result of independently rebuilding every private development branch.

The migration is now generating enough valuable upstream work that I would treat contributing to KStars and INDI as a permanent part of TelescopeYoke's development strategy.

I'd also maintain the dedicated KStars integration website page as a public contribution ledger, covering discoveries, evidence, submitted requests, accepted changes and releases. It should become something a KStars developer can visit and immediately understand what TelescopeYoke is giving back to their project.
