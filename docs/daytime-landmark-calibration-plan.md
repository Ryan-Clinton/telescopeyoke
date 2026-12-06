# Daytime landmark metrology and pointing calibration — research plan

**Status:** Deferred / not started as a separate workstream. Proposed 6 December 2026.
**Start condition:** The owner has concluded the current Dec compensation investigation (including an evidence-based verdict and any outstanding sky validation explicitly recorded). Do not divert that investigation into this one. Reuse its validated LED tracker and acquisition work; do not duplicate it.

## Question

Can ordinary fixed terrestrial landmarks turn TelescopeYoke into a repeatable daytime mount-metrology facility, and can independently known or inferred object orientations help establish a daytime absolute pointing model? Separate relative optical movement measurements from absolute sky-coordinate calibration. A successful landmark acquisition alone proves neither.

## Candidate targets

| Target | Proposed use | Main limitation |
|---|---|---|
| Existing alarm LED | Baseline point-source centroid, relative motion, reversal and settling tests | Saturation, seeing, false matches, finite range |
| Alternative conspicuous alarm housing | Rigid corners, edges, or LED if present; compare mono contrast | No assumption that an LED exists |
| Two visible domestic satellite dishes, including a more distant side-on dish | Rigid features, approximate radio boresight if geometry can be recovered | Offset-feed geometry, unknown model, installation errors or later movement |
| Directional television aerials | Boom and elements, approximate transmitter bearing, multiple independent orientation candidates | Unknown transmitter, perspective, installation tolerance, wind |
| Fixed architectural feature or surveyed distant mast | Relative motion; absolute line of sight if position and height are independently known | Survey uncertainty, occlusion, finite range |

The owner observed the more distant dish may be roughly 2–3 times farther away than the current alarm; this is an estimate, not a range measurement. Do not publish private addresses, identifiable house images, observer coordinates or landmark bearings. Keep local landmark catalogue and raw imagery outside the public repository. Publish only non-identifying derived measurements and synthetic/cropped reference material that does not reveal private premises.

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

### DL-05 — Experimental daytime pointing model
- [ ] Establish calibrated camera intrinsics, camera-to-mount rotation, observer position/height and true north reference. For surveyed targets, compute actual observer-to-target topocentric lines of sight with uncertainties. Model finite distance and relevant refraction where warranted.
- [ ] Determine which mount-model parameters are observable with the available landmark distribution. Fit only identifiable parameters; avoid circular validation using coordinates derived from the mount under test.
- [ ] Compare baseline mount pointing, relative-landmark-only model and model augmented with independently validated references. Separate training and held-out landmarks, and retain a held-out night/star plate-solve check.
- [ ] Report angular residuals, uncertainty, performance across orientation/pier side and repeatability on a different day. Compare with existing night calibration; never replace the night model unless independent testing supports the change.

### DL-06 — Findings and reusable capability
- [ ] Review related work on terrestrial collimation targets, artificial stars, machine-vision metrology, camera pose estimation and daytime telescope alignment before making novelty claims.
- [ ] Package validated capability as reusable landmark tooling with simulation, regression tests, measurement logs, safety/abort behaviour, and clear command documentation.
- [ ] Record the question, method, raw-data provenance, calibration, uncertainty, controls, unsuccessful attempts, held-out checks and limitations in the research record. Update validation/results only for demonstrated capabilities.
- [ ] Decide whether the evidence warrants a reproducible technical report or DOI. A DOI is a publication mechanism, not proof of novelty or validation.

## Decision gates

1. **Measurement gate:** no quantitative mount claims until tracking integrity and optical uncertainty are demonstrated.
2. **Relative metrology gate:** repeated movements and reacquisitions produce defensible measurements under stated conditions; otherwise investigate or document the limitation.
3. **Absolute reference gate:** if consumer aerial/dish orientation is not independently identifiable with useful uncertainty, retain those objects solely as relative landmarks. Surveyed lines of sight are preferable.
4. **Pointing model gate:** improvement on held-out targets and subsequent astronomical plate solves, not only on fitted landmarks. A negative result is a valid outcome.

## Operating rules and handoff

- Dec compensation remains the current priority. This plan is not permission to start new hardware experiments now.
- Use daylight and clouded periods for engineering; reserve suitable clear sky for outstanding astronomical validation.
- Existing hardware safety, collision/limit checks and independent solar exclusion must remain active throughout acquisition, recovery and any fast moves. Abort on uncertainty; never search through the Sun.
- Once the owner starts this workstream, proceed through the packages without unnecessary approval stops; report actual blockers and results. Keep a dated record of progress and the next concrete action.
- First action on resumption: read the Dec verdict and validated landmark measurement code, then run DL-01. No new code or live tests have been performed by writing this plan.
