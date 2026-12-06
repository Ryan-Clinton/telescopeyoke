# Starless polar alignment and daytime landmark metrology — research and publication plan

**Status:** Deferred / not started as a separate workstream. Proposed and expanded 6 December 2026.
**Publication objective:** Produce a reproducible research report for DOI-backed archival publication (e.g. Zenodo), including negative results if the experiment disproves the hypothesis. No DOI has been reserved or minted.
**Start condition:** The owner has concluded the current Dec compensation investigation (including an evidence-based verdict and any outstanding sky validation explicitly recorded). Do not divert that investigation into this one. Reuse its validated LED tracker and acquisition work; do not duplicate it.

## Question

Can ordinary fixed terrestrial landmarks turn TelescopeYoke into a repeatable daytime mount-metrology facility, and can independently known or inferred object orientations help establish a daytime absolute pointing model? Separate relative optical movement measurements from absolute sky-coordinate calibration. A successful landmark acquisition alone proves neither.

## Flagship research question: starless polar alignment

**Working paper title:** *Starless Polar Alignment: Camera-Based Calibration of Equatorial Telescope Mounts Using Existing Terrestrial Radio Infrastructure.*

Can an optical telescope recover the direction of Earth's rotation axis in fully overcast daylight by observing existing directional radio infrastructure (TV aerials and satellite dishes), without requiring the Sun, stars, a precision compass or purpose-built reference targets?

Distinguish two experiments:
- **Cold start:** infer absolute orientation from previously uncalibrated objects, independently known transmitter/satellite directions and calibrated imaging/mount geometry.
- **Alignment recovery:** after a verified astronomical alignment, calibrate local landmark directions and test whether daytime observations can recover or check the polar axis after a deliberate disturbance. This is a separate, potentially more accurate method; it does not prove cold-start alignment.

Neither experiment assumes that centring a landmark or changing GoTo coordinates physically aligns the RA axis. Fit the orientation of the actual mechanical RA axis in the local east-north-up frame from independently constrained camera poses and known RA/Dec rotations, accounting for cone error, encoder zero offsets, backlash, flexure and finite range. Compare that axis with the local celestial pole (true north and latitude in the northern hemisphere, with consistent geodetic conventions). Report signed azimuth and altitude adjustment errors and total angular separation. Validate observability and parameter degeneracies in simulation before attempting a real solution. One 3D direction alone leaves rotation about that direction unconstrained; parallel dishes do not remove this degeneracy. Use nonparallel directional constraints, an independently calibrated vertical, or surveyed lines of sight as needed, and declare any auxiliary sensors used. Any mechanical adjustment must be separately authorised and measured; software pointing correction is not polar alignment.

## Initial prior-art survey (6 December 2026)

These are starting references for the literature review, not a claim of priority:

| Source | Relevant precedent | Distinction |
|---|---|---|
| [Joseph Cali, Google Earth Polar Alignment Methods](https://joe-cali.com/astronomy/articles/Google-Earth-Polar-Alignment/index.html) | Uses terrestrial structures of known geographical orientation for daytime mount alignment | Does not derive the reference direction from a TV transmitter or satellite |
| [British Astronomical Association, Using a polarscope (2021)](https://britastro.org/2021/using-a-polarscope) | Distant aerial as a target for polar-scope collimation | Optical/mechanical collimation, not absolute celestial-pole alignment from the aerial's reception direction |
| [Sky & Telescope, How can I polar align in the daytime?](https://skyandtelescope.org/astronomy-resources/astronomy-questions-answers/polar-align-in-daytime/) | Solar-shadow orientation | Requires sunlight; useful comparator, not the proposed method |
| [Ralf Schlatterbeck, dish-orientation](https://github.com/schlatterbeck/dish-orientation) | Existing software to estimate dish azimuth/elevation from a photograph | Relevant geometry and potential reusable prior art; review assumptions, inputs, licence and uncertainty before adoption |
| [Blockstream Satellite, Antenna Pointing](https://blockstream.github.io/satellite/doc/antenna-pointing.html) | Azimuth/elevation and offset dish geometry | Forward installation problem, not astronomical polar alignment |

Initial web searches found no direct demonstration of automated optical equatorial polar alignment using the inferred receiving directions of ordinary existing television aerials and satellite dishes. This is **not** an exhaustive literature or patent search and does not establish novelty. In particular, image-based dish orientation and landmark-assisted polar alignment already exist. The candidate contribution is their combination, observability analysis, uncertainty-aware estimation and independently validated polar-axis recovery. Search ADS, arXiv, Google Scholar, IEEE/engineering literature, patents, amateur forums and open-source repositories; record exact queries, dates, sources and relevant negative search results. Include related work on polar-mounted satellite antennas and image-based absolute heading estimation, and narrow or revise the novelty claim if closer work is found.

## Candidate targets

| Target | Proposed use | Main limitation |
|---|---|---|
| Existing alarm LED | Baseline point-source centroid, relative motion, reversal and settling tests | Saturation, seeing, false matches, finite range |
| Alternative conspicuous alarm housing | Rigid corners, edges, or LED if present; compare mono contrast | No assumption that an LED exists |
| Three candidate domestic satellite dishes, including an owner-controlled reference and a more distant side-on dish | Rigid features, approximate radio boresight if geometry can be recovered | Offset-feed geometry, unknown model, installation errors or later movement |
| Directional television aerials | Boom and elements, approximate transmitter bearing, multiple independent orientation candidates | Unknown transmitter, perspective, installation tolerance, wind |
| Fixed architectural feature or surveyed distant mast | Relative motion; absolute line of sight if position and height are independently known | Survey uncertainty, occlusion, finite range |

The owner observed the more distant dish may be roughly 2–3 times farther away than the current alarm; this is an estimate, not a range measurement. Do not publish private addresses, identifiable house images, observer coordinates or landmark bearings. Keep local landmark catalogue and raw imagery outside the public repository. Publish only non-identifying derived measurements and synthetic/cropped reference material that does not reveal private premises.

## Site availability and experimental sequence (updated 6 December 2026)

The initial site has three candidate satellite dishes, one owner-controlled. Their optical visibility, safe accessibility, operating status, orientations and orbital slots are unverified. Suitable TV aerials will require a different site. Keep precise locations, sightlines and identifying images private.

- **Phase A — satellite dishes at the initial site:** begin after the Dec work concludes. Establish whether each dish can be observed safely and focused on, with sufficient feature coverage and suitable perspective. Use the owner-controlled dish as a potential independent geometry/boresight reference: identify its model, obtain manufacturer dimensions/offset angle, and independently verify its reception direction if feasible. Do not assume that it is accurately aligned or move it merely for research. Use safe ground-level measurements or qualified assistance; no roof access is required. If a nearby dish is beyond the telescope's focus range, inaccessible to the equatorial mount, or unsuitable for imaging, use separate calibrated photographs or independent measurements instead, documenting how those measurements relate to the telescope frame. Model finite-distance parallax explicitly.
- **Phase B — TV aerials at a second site:** obtain permission and select targets with useful view angles and plausible transmitter assignments. Independently determine the observer coordinates and mount/camera calibration at that site; do not combine measurements across sites as if they shared a local reference frame. Compare site-specific results before evaluating a fused estimator.
- Three dishes aimed at the same geostationary slot may corroborate one direction but cannot alone constrain a full three-dimensional rotation. Check orbital-slot hypotheses and rank/conditioning; use a separately measured vertical, nonparallel direction or surveyed reference where needed. Test and report the dish-only method as its own result, including whether it requires auxiliary constraints.
- Proceed with Phase A without waiting for TV aerials. Treat the aerial-only and fused comparisons as pending until suitable observations exist. Revise trial logistics before collecting outcome data if necessary, without silently dropping planned comparisons.

### Initial dish-direction hypothesis and blind geometry test

The owner reports that, by eye, the dishes appear to face approximately towards an existing coat-hanger landmark. This is a qualitative observation only, consistent with the working hypothesis that they were installed for Sky/Freesat (Astra 28.2°E), not confirmation of their orbital slot or current alignment.

- [ ] Check the coat hanger's saved position, derive its approximate true azimuth using the existing mount calibration and compare privately with the independently calculated Astra direction. Record the provenance and uncertainty of that azimuth. It is a coarse plausibility check, not an independent absolute reference unless separately surveyed; its line of sight is also not a measurement of dish boresight.
- [ ] Catalogue the three dishes under anonymous IDs, with viewing angles, estimated distances, focus feasibility, visible features and installation/model evidence. Keep local coordinates, bearings and identifying images private.
- [ ] First blind experiment: reconstruct the boresight of each dish independently from images and calibrated camera/mount geometry, withholding expected satellite directions and the coat-hanger bearing from the reconstruction. Freeze the estimates and uncertainties before comparison. If absolute camera orientation is unavailable independently, compare the recovered vectors in a common instrument frame first; do not claim absolute boresights or identify an orbital slot from a circular fit.
- [ ] Compare the recovered vectors pairwise (angular separations and uncertainties), then against plausible satellite directions in a separately calibrated world frame. Test whether a common-slot hypothesis is supported or whether any dish is inconsistent, misaligned or aimed elsewhere. Record ambiguous and failed reconstructions.
- [ ] Where practical, independently verify the owner-controlled dish's model, geometry and receiving direction. Distinguish validation of image-based reconstruction from validation of the full starless polar-alignment estimator.
- [ ] Treat shared Sky alignment as one directional constraint with potentially correlated errors, not three independent absolute directions. Do not tune the reconstruction towards Astra and then count agreement with Astra as blind validation.

## Work packages (in order)

### DL-01 — Baseline and measurement integrity
- [ ] Review the Dec investigation results, existing landmark commands, saved reference images and tests. Reuse the production acquisition and safety paths.
- [ ] Confirm the existing LED is reliably identifiable, not just the brightest feature; use a bounded search region, subpixel centroid, uncertainty and ambiguity rejection. Verify the algorithm handles motor motion without optical movement during slack.
- [ ] Compare focus, modest defocus, exposure, gain and filter settings. Preserve astronomical focus separately. Measure stationary RMS, peak excursions, bias, dropouts and drift; record image scale and timing.
- [ ] Aim for <=0.5 arcsec stationary centroid RMS where conditions permit; report uncertainty and confidence intervals rather than declaring a pass from RMS alone. Measure short-lived overshoot with adequate temporal sampling.
- [ ] Validate known synthetic shifts and deliberately ambiguous/incorrect matches. Reacquisition must not silently join incompatible coordinate tracks.

### DL-02 — Build the local landmark catalogue
- [ ] Acquire safe candidate targets using existing mount limits and Sun avoidance. Do not assume an object is accessible or allow unrestricted searches. No pointing at windows, people or private activity.
- [ ] Record local-only ID, approximate range and uncertainty if available, mount orientation/pier side, time, camera/focus/exposure, template and stable feature coordinates, weather, and quality metrics.
- [ ] Compare the current LED with the alternative alarm, dishes and aerials. Use multiple stable corners or edges and robust registration for extended objects rather than treating them as point sources.
- [ ] Repeat automatic reacquisition from several known offsets, at different times and conditions; report success fraction, error, duration, false positives, and repeatability. Use the best measured target, not the most visually conspicuous.

### DL-03 — Relative mount metrology
- [ ] Use validated optical measurements to quantify commanded versus observed displacement, backlash by direction, settling, repeatability, axis coupling and position-dependent effects.
- [ ] Compare different mount orientations and gravitational loads. Treat range, image scale, seeing, wind, flexure, axis translation and camera rotation as possible confounders; finite-distance parallax is not assumed negligible.
- [ ] Compare daytime results against corresponding night/star measurements. Do not claim equivalent on-sky precision without evidence.

### DL-04 — Independent orientation hypotheses
- [ ] Satellite dishes: research plausible geostationary orbital slots (e.g. Astra 28.2°E, 19.2°E, Hotbird 13°E), compute topocentric azimuth/elevation using private observer coordinates and documented geodesy. Treat candidates as hypotheses; dishes may be abandoned, misaligned or moved.
- [ ] Recover dish geometry from identifiable reflector rim, feed/LNB, support arm and model dimensions if available. Domestic offset-fed reflectors do not point along the apparent face normal or feed arm. Do not infer a full 3D boresight from a single projected angle without sufficient independent geometry. Investigate calibrated multi-view or measured constraints if feasible; report unidentifiable parameters.
- [ ] TV aerials: obtain authoritative transmitter coordinates and heights (Ofcom transmitter data and terrain/site records); calculate true bearings and uncertainty for plausible main stations and relays, including Limavady, Divis/Belfast and other locally plausible transmitters. Do not assume the nearest or strongest station is the selected one.
- [ ] Identify aerial type, boom, reflector/director ordering and polarization where visible. Account for projection, possible 180-degree ambiguity, unknown tilt, broad receiving beam and installation tolerances. Use multiple independent installations to test consistency, not as automatic confirmation.
- [ ] Compare inferred directions with independently established camera orientation and transmitter/satellite predictions. Multiple objects sharing a direction improve corroboration but may share systematic errors. A telescope pointing *at* an aerial or dish is not pointing in that object's receiving direction.
- [ ] Rank sources as surveyed reference, independently validated orientation, plausible hypothesis or rejected. Do not use unverified consumer installations as precision absolute references.

### DL-05 — Experimental daytime pointing and polar-axis model
- [ ] Establish calibrated camera intrinsics, camera-to-mount rotation, observer position/height and true north reference. For surveyed targets, compute actual observer-to-target topocentric lines of sight with uncertainties. Model finite distance and relevant refraction where warranted.
- [ ] Determine which mount-model parameters are observable with the available landmark distribution. Fit only identifiable parameters; avoid circular validation using coordinates derived from the mount under test.
- [ ] Compare baseline mount pointing, relative-landmark-only model and model augmented with independently validated references. Separate training and held-out landmarks, and retain a held-out night/star plate-solve check.
- [ ] Report angular residuals, uncertainty, performance across orientation/pier side and repeatability on a different day. Compare with existing night calibration; never replace the night model unless independent testing supports the change.

### DL-05A — Preregistered polar-alignment experiments
- [ ] Define the primary metric before hardware trials: angular separation between the estimated mechanical RA axis and the independently measured celestial pole. Record signed altitude/azimuth errors, uncertainty, solution rate (including non-solutions), time and repeatability. Evaluate estimated correction accuracy separately from achieved physical alignment.
- [ ] Simulate camera projection, mount geometry, finite distance, direction ambiguities, realistic dish/aerial misalignment and correlated installer bias. Check rank/conditioning, recoverability and sensitivity to wrong transmitter assignments; use held-out simulated configurations.
- [ ] Compare compass + latitude/inclinometer, surveyed terrestrial bearings, aerials only, dishes only, fused aerial/dish constraints, and previously night-calibrated landmarks. Also compare with the existing nighttime method. Declare all priors and additional sensors; compare methods on equivalent starting conditions.
- [ ] Keep independent astronomical plate-solve/polar-axis measurements hidden from the cold-start estimator. For recovery, separate the initial night calibration from later independent validation. Deliberately perturb the mount in altitude and azimuth (within safe limits, with owner approval); use a balanced range of perturbations, repeat on separate days, randomise/blind where practical, and avoid choosing the best successful run. Record hardware settings and environmental conditions.
- [ ] Pre-register a minimum of 20 independent attempts per main method if feasible, spread across at least three days and multiple starting errors. Report all attempts and interval estimates, and label smaller samples exploratory. Determine any changes before examining held-out results. Do not treat repeated frames of one alignment as independent trials.
- [ ] Freeze each daytime estimate before revealing the night reference. When clouds prevent immediate reference acquisition, leave the mount physically unchanged or explicitly mark the trial unvalidated. Do not use a single ordinary plate solve as ground truth for the polar axis: use a validated multi-RA-position astronomical polar-alignment method or independent drift alignment, with reference uncertainty.
- [ ] Conduct an ablation study removing each reference class and test single-object vs multi-object estimates. Quantify systematics separately from random error. Test the effect of unknown/moved dishes, ambiguous aerials and target geometry. Do not assume averaging eliminates shared alignment bias.
- [ ] Compare measured results with the following proposed milestones (not promised capabilities): 2° / 120′ basic; 0.5° / 30′ useful rough alignment; 0.1° / 6′ strong practical result; 0.05° / 3′ excellent; 1′ ambitious. Report the fraction of trials meeting each milestone and uncertainty. Target 0.1° for a useful practical method, but a well-controlled negative finding is publishable; distinguish cold-start and recovery performance and claim only what the evidence supports.
- [ ] If successful, demonstrate a complete daytime-to-night workflow with no polar-axis re-adjustment before independent validation, and assess tracking/drift implications. Never claim a guiding or long-exposure improvement from polar-axis estimates alone.

### DL-06 — Findings and reusable capability
- [ ] Review related work on terrestrial collimation targets, artificial stars, machine-vision metrology, camera pose estimation and daytime telescope alignment before making novelty claims.
- [ ] Package validated capability as reusable landmark tooling with simulation, regression tests, measurement logs, safety/abort behaviour, and clear command documentation.
- [ ] Record the question, method, raw-data provenance, calibration, uncertainty, controls, unsuccessful attempts, held-out checks and limitations in the research record. Update validation/results only for demonstrated capabilities.
- [ ] Prepare a DOI-ready report regardless of whether the proposed cold-start method succeeds, provided the work is methodologically sound. Include abstract, related work and novelty limits, hypotheses, geometry/derivation, observability, instruments, preregistered protocol, uncertainty budget, comparator and ablation results, negative results, independent night validation, discussion, limitations, and reproducibility instructions.
- [ ] Freeze the code revision and release a privacy-safe reproducibility package: analysis scripts, simulation inputs, synthetic or consented/non-identifying images, derived measurements with uncertainties, run manifests and checksums, test results, environment/dependencies, licence and citation metadata. Explain any raw-data access restrictions; do not publish identifiable home imagery, local coordinates or reconstructable private geometry. Provide a synthetic end-to-end reproduction.
- [ ] Have a separate reviewer audit the geometry, statistical analysis, novelty wording, independence of validation and reproducibility before release. Resolve or explicitly disclose findings.
- [ ] Prepare a versioned Zenodo (or equivalent) deposit with title, owner-approved authorship and contributor credits, abstract, keywords, licence, repository/release links and archived report/data/code. Obtain owner approval before publishing or minting a DOI; record the actual DOI and version in the repository after publication. A DOI is an archival identifier, not peer review or proof of novelty.

## Decision gates

1. **Measurement gate:** no quantitative mount claims until tracking integrity and optical uncertainty are demonstrated.
2. **Relative metrology gate:** repeated movements and reacquisitions produce defensible measurements under stated conditions; otherwise investigate or document the limitation.
3. **Absolute reference gate:** if consumer aerial/dish orientation is not independently identifiable with useful uncertainty, retain those objects solely as relative landmarks. Surveyed lines of sight are preferable.
4. **Pointing model gate:** improvement on held-out targets and subsequent astronomical plate solves, not only on fitted landmarks. A negative result is a valid outcome.
5. **Polar-axis gate:** independent astronomical measurement of the mechanical RA axis, with quantified errors, before claiming daytime polar alignment. Cold-start and recovery verdicts are separate.
6. **Publication gate:** reproducible evidence, reviewed claims, privacy-safe archive and owner approval. No requirement to manufacture a positive result.

## Operating rules and handoff

- Dec compensation remains the current priority. This plan is not permission to start new hardware experiments now.
- Use daylight and clouded periods for engineering; reserve suitable clear sky for outstanding astronomical validation.
- Existing hardware safety, collision/limit checks and independent solar exclusion must remain active throughout acquisition, recovery and any fast moves. Abort on uncertainty; never search through the Sun.
- Once the owner starts this workstream, proceed through the packages without unnecessary approval stops; report actual blockers and results. Keep a dated record of progress and the next concrete action.
- First action on resumption: read the Dec verdict and validated landmark measurement code, then run DL-01. No new code or live tests have been performed by writing this plan.
