# Weather: established products, tried (18 December 2026)

**What runs now.** Rain: `rain.py` decides from the Met Office radar composite,
the pySTEPS nowcast and the IMPROVER blend ([the states](../alerts.md#what-the-rain-watch-decides)).
Cloud: `clouds.py` reads EUMETSAT's operational Cloud Mask. RainViewer, our own
rain movement and our cloud thresholds are removed. Installing it:
[Setup](../setup.md#rain-and-cloud).

**What is shown, and what is not.** Over 26 showers of a seven-day replay the
nowcast alone warned of 23 (median 40 min ahead, 14% of warnings false); with
IMPROVER at 60%, all 26 (55 min, 16%). The combined rule was chosen on those
same showers, so this is not independent evidence. The first scored day is
21 December 2026 ([Weather](../weather.md#rain)).

**Everything below is the dated record** of 17 and 18 December 2026, in the order
it was found. Where it says what is in use or still to do, the lines above hold.

What each established product or library was found to give TelescopeYoke's site, checked by
using it, not from its documentation alone. The baseline is the present code (`clouds.py`,
`rain.py`). At the time nothing here replaced anything: each replacement is scored against the kept
nights first (`cache/sky_predictions.jsonl`, `sky_horizons.jsonl`, `sky_seen.jsonl`).

| Product | Tried | What it gives here | Blocker |
|---|---|---|---|
| EUMETSAT MTG Cloud Mask (EO:EUM:DAT:0678) | Downloaded through EUMDAC 00:41 UT 18 December (00:20-00:30 scan, 7.8 MB zip, read by Satpy `fci_l2_nc`, `cloud_state`): site pixel cloud free; within 10 km 29 free, 1 opaque; within 50 km 459 free, 82 partial, 228 opaque. Scoring against the kept nights still to do | The 23:40-23:50 UT full disc was listed at 00:00: about 10-20 min after its scan. 97,536 products | None: signed in 18 December (`eumetsat_login.py`) |
| Optimal Cloud Analysis (0684) | Catalogue search | Search timed out once (20 s) | As above |
| Cloud Top Temperature and Height (0681) | Downloaded 00:58 UT 18 December with the same sign-in | 86 MB a full disc every 10 min: too large to fetch each look; the Data Tailor (same sign-in) can cut a region | None for access; size |
| Atmospheric Motion Vectors (0676) | Downloaded 00:58 UT 18 December with the same sign-in (IR 3.8 um set, 3.4 MB) | Measured cloud-drift winds by height, every 20 min. The 00:20-00:40 UT set had 13 vectors within 150 km of the site (of 40,927), each with speed (m/s), direction, pressure (407-750 hPa there), height and their errors: few, and spread over levels, so a movement for one layer near the site rests on a handful; the 10.5 um set and the quality fields are to be read before using them | None |
| EUMDAC 4.0.0 | Installed (`cache/weather-venv`) | The official client: search, download, tailor. Since 16 December 2026 the Data Store APIs are v2 with OAuth2: EUMDAC 4.0.0 signs in with the user portal's username and password (`eumdac auth --interactive`), not a consumer key and secret; the old api-key page fails for a new account ("Unable to get or create subscriptions for user", 18 December). v1 ends in January 2027 | None now: `eumetsat_login.py` uses EUMETSAT's browser sign-in (authorisation code with PKCE, its Data Store guide's option 1), so an account signed in with Google needs no password; EUMETSAT gave a code at once on 18 December. The code lasts under a minute and is pasted into the command |
| Satpy 0.60.0 | Installed | Has `fci_l2_nc`, the reader for MTG FCI level 2 NetCDF (the cloud products) | Data, as above |
| pySTEPS 2.1.0 | Installed; run on a Met Eireann file | Its ODIM importer wants a composite (`projdef`): it failed on a single-radar volume | None now: the Met Office's own 1 km composite is read unchanged (18 December, below) |
| Met Eireann open radar | Downloaded `T_PAGZ41_C_EIDB_20261217235000.h5` from https://opendata2.met.ie/radar/latest/, no account | ODIM H5rad 2.3 polar volumes (PVOL), every 5 min, 10 elevations, 1 km x 250 km, DBZH; Dublin radar (53.43 N, 6.24 W). The site is 183 km away: inside the range, but the 0.5 degree beam is about 3.5 km up there, over low showers. The Shannon file at the same time was empty (196 bytes). Hourly composites (PASH) only. CC BY 4.0 | For pySTEPS: gridding the volumes into a composite (wradlib), work not done |
| Open-Meteo UKV (in use) | Its own docs page read | "Hourly", updated "Every hour", and "UKMO open-data has an additional delay of 4 hours". The 15-minute steps are not the model's own | None: `rain.py` now says so in its line |
| Met Office Weather DataHub (account in use) | Its Land Observations key tried on Site-Specific and Atmospheric Models | Both refused it (HTTP 403): the key is per product | Subscribing to another product (free tiers exist) is a change to the owner's account |
| INDI Weather Safety Proxy | Run on its own server, properties listed | Runs a script (`WEATHER_SAFETY_SCRIPT`) or URL and turns its answer into INDI's weather state, which Ekos acts on (OK, Warning, Alert) | Not wanted (the owner, 18 December): Ekos only focuses here, and parking protects nothing in the rain; the rain watch's alarm gets the kit brought in |
| INDI weather drivers installed | Listed | `indi_openweathermap_weather`, `indi_watcher_weather`, `indi_sqm_weather` and others | OpenWeatherMap needs a key |
| Google Weather minute precipitation | Demo key got 18 December 10:45 UT; `forecast/minutes:lookup` answers for the site in 15-minute segments for 6 h | Not kept: the Maps Service Specific Terms (B.22, modified 16 December 2026) allow minute forecast values cached for one hour, then deleted, and the demo key is for testing only. A 2-hour forecast cannot be held until it can be judged, so it is not evaluated; the four rows kept on 18 December were deleted | Its terms |
| OpenWeather One Call minute rain | Not tried | | Needs billing details on file, even inside the free allowance |
| NWC SAF EXIM | Not tried | | Registration, an RTTOV licence and local processing; only if the ready-made products fall short |

## What follows

- The EUMETSAT cloud mask is the first replacement to try: it arrives in about 10-20 minutes and
  is the operational answer to "is this pixel cloud", the question `clouds.py`'s thresholds guess
  at. It needs only a free EUMETSAT account.
- For rain, Met Eireann's open volumes are free and cover the site, but only through one radar
  183 km off. The Met Office's gridded UK composite is the one used (below): pySTEPS reads it as
  it is.
- `rain.warning_state()` is the one rain decision, for the watch and the dawn flats. No
  proxy into INDI: Ekos only focuses here, and the kit is protected by being brought in.

## From trial to use: one cloud system, not two

The Cloud Mask is EUMETSAT's own clear/cloud call, so it is a replacement for our
thresholds, not a third opinion beside them. In order:

1. Each sky look records the Cloud Mask's call over the site beside ours (the newest
   10-minute scan, 7.8 MB, read with Satpy), timed at the scan's own time, not the
   download's (a scan is 10-20 min old when it can be had), so both are judged by the same
   star rule in `--scores`, each version of the code apart. Running since 18 December 11:43
   (`products.py --every 15`); `--scores` has its line ("Cloud Mask at the site ..."), our
   own call at the nearest picture beside it on the same looks. First row: 11:30 UT scan,
   site partly cloudy, 7% clear within 10 km.

   First score (18 December, `products.py --backfill 30`: 42 scans at the times of kept
   camera looks, 6 nights from 18 November to 5 December), each judged only on looks with a
   picture of ours within 10 minutes too, ours at the picture nearest the scan: on the same
   27 looks the Cloud Mask 16 right, ours 16 right. Its commonest miss: the site pixel clear
   with the camera seeing cloud (9). A satellite pixel over the garden is not the
   telescope's line of sight, so neither figure is a measure of the product itself.

   What decides the change is practical suitability, not out-scoring EUMETSAT: the scan is
   ready 7-20 min after its end (seen 18 December), every 10 min, through the night; it
   agrees with the camera at least as often as our call does; and it is had on the nights
   that matter. If those hold over the coming observing nights (the count is in
   `--scores`), the change is made; there is no fixed number of nights.

   Done 18 December 2026: `clouds.py` reads clear and cloud from the operational mask on each
   view's own grid (`cloud_masks()`, made by `metoffice.py --grid` in the weather environment):
   the site's word (`mask_verdict`), the nearest clear sky, the band and its edge, the gaps and
   their growth (`_trend`). Unprocessed pixels stay unknown, never cloud. The brightness
   threshold, `verdict()`, `microphysics()` and its colour rules, and CLEAR_MARGIN and
   BROKEN_MARGIN are gone. The 10.5 um pictures remain for the cloud's movement only.
2. (Done, above.)
3. The approach's movement is the next candidate: the Atmospheric Motion Vectors are
   measured cloud-drift winds, in place of our phase correlation and the model's winds,
   used by their own quality and height near the site: they are tracked features, not a
   movement for every edge.
   Not before step 2: one replacement at a time, each scored.

What stays ours: the reading of the products for one site and the scoring against the
camera, which no product does.

## Rain: our radar against what was seen

`products.py` keeps our radar's answer every 15 min with the Met Office station's report.
`--scores` judges each quarter-hour of the next 2 h, timed from the radar's picture and for
the rain's own predicted spell, against the radar's pictures over the site in that quarter
(an estimate over the garden, from the same radar) and against the station's report in the
one quarter that holds its time (independent, but at the station, hourly). A look that
failed, was stale or saw rain near with its movement unknown made no call and gets no
credit.

## Finished national products, tried 18 December 2026 (14:00-14:35 UT)

Each was fetched live for the site (55.073 N, 6.499 W) with no account, and read with the
library meant for it in `cache/weather-venv`. Trial files are in `cache/trials/`.

| Source | Got | At the site | Cadence, delay seen | Access, licence | Would replace |
|---|---|---|---|---|---|
| Met Office radar composite (`s3://met-office-radar-obs-data`, ODIM HDF5, 1 km rain rate) | 14:15 file plus 13:30-14:00 | Pixel 0.4 km off; nothing missing within 60 km; rain 3.1 km off, 0.43 mm/h max within 10 km | **Every 15 min** (not 5), each out about 5 min after its time (14:15 out at 14:20:50) | Anonymous S3, about 0.85 MB a file, 2-year archive | RainViewer tiles, their colour decoding, our movement estimate (phase correlation and the wind fallbacks) and our arrival extrapolation in `rain.py` |
| pySTEPS on that composite (installed release, xarray API) | Lucas-Kanade motion and extrapolation nowcast, library defaults, 4 frames, 400 km box | 14:30 0.08 mm/h, dry from 15:00; motion 34 km/h | 0.9 s to compute | Installed | The same code as above. Its ODIM importer read the Met Office file unchanged |
| Met Office IMPROVER blend, spot (`s3://met-office-uk-spot-probabilities`) | 14:00 blend: rain rate at 15:00 and 16:00; 13:00 blend: total cloud at 15:00, 18:00, 21:00 | Spot site 00350223 is **0.6 km off**. Chance of any rain 3% at 15:00, 5% at 16:00. Chance of cover above 7/8 at 18:00 is 100% | New blend every 15 min, out 15-19 min after its time; **hourly validity times**; total cloud is not in every blend's first hours | Anonymous S3, about 0.4 MB a parameter-hour, 30 days kept | Open-Meteo UKV rain (`feeds.ukv_rain`), our model-versus-radar rules in `warning_state`, and the forecast centres' cloud hours in `--approach` |
| KNMI MTG-CPP via WCS (anonymous host `anonymous.api.dataplatform.knmi.nl`) | 14:00 cloud mask and cloud top height, a 6 x 3 degree box, NetCDF | Site clear; 55% cloudy within about 10 km; cloud tops around 450 m | 10-min scans; the 14:00 scan was there at 14:32; 35-68 KB in 2-4 s | No key (1 request/s per IP, shared hourly quota); a free registered key is the reliable route. CC BY 4.0 | The 10.5 um threshold mask, `microphysics()` and its colour rules, and CLEAR_MARGIN in `clouds.py`. Unlike EUMETSAT's own full-disc files, this is regional and needs neither Satpy nor EUMDAC, only a NetCDF reader |
| Met Office minute land observations (`s3://met-office-land-observations-data`) | 12:00-12:59 files for 8 Northern Ireland stations | Rain gauges every minute at Altnahinch Filters (15.4 km) and Giant's Causeway (17.5 km). Ceilometer cloud cover at Ballypatrick (25 km), Magilligan (30 km) and Aldergrove (49 km) | An hour's file out about 1 h after the hour ends; 7 days kept | Anonymous S3 | The hourly station report as the second "seen" in the rain scores. Nearby stations, not the garden |
| EUMETNET OPERA (`s3.r1.cloud.eumetsat.int/openradar-24h`) | 14:25 composite reflectivity (DBZH, 3 MB); RATE and ACRR also kept | Covered: 9 dBZ at the site, nothing missing within 150 km. **The UK is not among the contributing countries** (Ireland is) | DBZH every 5 min, out about 4 min later; RATE less often | Anonymous, CC BY 4.0; 24 h store. The EDR point query gave no data (HTTP 204) | Nothing the Met Office composite does not do better here: it has the UK radars. Kept as the fallback |

Not tried this round: EUMETSAT OCA (0684) and precipitating clouds (1195); EXIM; HARMONIE; LibreWXR.
Cloud mask and height now come regionally from KNMI. OCA's night retrievals are limited, and
1195 is not a forecast.

**What this changes.** Both halves have a finished replacement within reach:
- **Rain watch:** read the Met Office composite every 15 min, run pySTEPS's extrapolation
  nowcast, and read the site. That replaces RainViewer, our motion estimate and our arrival
  rules. IMPROVER's spot chance of rain replaces the Open-Meteo UKV rain and the
  model-versus-radar rules.
- **Cloud:** KNMI's regional cloud mask replaces our threshold mask and microphysics. The
  gap, band and edge code then reads it unchanged.

What stays is ours: the alarm, the phone and lights, the schedule, and the scoring against the
camera.

The cost, measured: a 15-minute radar against RainViewer's 10, and the composite's 5-minute
delay. The rain watch is not switched until it has run alongside RainViewer through
wet spells.

## Integration and replay, 18 December 2026

Running every 15 min in `products.py` since 15:16 UT (`metoffice.py`), with no alarm of its own:
the Met Office composite and pySTEPS nowcast (`cache/met_nowcasts.jsonl`), and the IMPROVER
spot blend at 00350223, 0.6 km off, each validity hour with its thresholds and blend time
(`cache/improver_spot.jsonl`). The rain watch (`rain.py`, RainViewer) remains the alarm.

**Cloud feed.** First appearance of a scan, polled each minute from 15:16 to 15:45 UT,
measured from the scan's end:
- EUMETSAT's own Cloud Mask: 7.3-7.9 min (3 scans).
- KNMI: 13-14 min (2 scans; its times are the scan's start, seen 23-24 min after it). Its
  anonymous service then answered 403 (the shared hourly quota).

EUMETSAT's mask is the feed (`clouds.MASK_FEED`). It also keeps "partly cloudy", which KNMI's
two-valued mask does not. Its scan is made on the clouds.py view's own grid in about 6 s.

**Rain replay** (`metoffice.py --replay 7`, 11-18 December, `cache/rain_replays.jsonl`):
- **Method.** At each quarter-hour, the nowcast from the four frames to then, issued 5 min
  after its last frame. A shower is the composite over the site turning wet after half an hour
  dry. A warning is rain predicted within 60 min of its own time; lead time is counted from
  the earliest warning in the 90 min before onset (so 85 min is the most it can show).
- **Result.** 26 showers. The nowcast warned of 25 (lead 10-85 min, median 70) and missed one
  (14 December 09:30). It gave 37 false alarms in 673 nowcasts (5.5%).
- **Our own predictions.** These are kept only when the watch ran: before 10 of the showers. They
  warned of all 10, with leads of 38-83 min against the nowcast's 40-85 on the same showers. They
  gave 15 false alarms in 107 looks (14%).
- **Limits.** What was seen is the same Met Office composite the nowcast is made from, which
  favours it; ours is drawn from RainViewer's merge of the same radars. Times are on 15-min
  frames, so a shower is placed within 15 min.

**IMPROVER replay** (`--improver-replay 7`): each hour's P(rain rate above 0) from the blend an
hour before, against the composite over the site at that hour, 154 hours:

| IMPROVER said | Hours | Rain seen |
|---|---|---|
| under 10% | 84 | 1% |
| 10-30% | 28 | 14% |
| 30-60% | 16 | 25% |
| over 60% | 26 | 58% |

These are hourly instants: nothing finer is read from it.

**Retired so far.** From `clouds.py`: the brightness thresholds, `verdict()`,
`microphysics()`, `_sun_up()`, CLEAR_MARGIN and BROKEN_MARGIN (net 78 lines fewer).

**Superseded** by the corrected replay and the switch below (the figures above scored a
60-minute rule, and could count one warning both right and a false alarm).

## The rain watch on the Met Office products, 18 December 2026

**Replay, corrected** (`metoffice.py --replay 7`, 11-18 December):
- **Rule.** The alarm's own: rain over the site, or due within 45 min of when the forecast was
  had (its frame plus 5 min).
- **Scoring.** A warning is right when rain is seen over the site within 60 min of it, and a
  false alarm otherwise, never both. A shower's lead time comes only from a right warning.
  Unmeasured radar pixels are unknown, never dry; pySTEPS carries the unmeasured area with the
  same motion.

| Rule | Showers warned of (26) | Median lead | Warnings | False alarms |
|---|---|---|---|---|
| pySTEPS nowcast alone | 23 | 40 min | 213 | 30 (14%) |
| nowcast, or IMPROVER's chance of rain 60% or more within 45 min | **26** | 55 min | 240 | 39 (16%) |

- **Against our old predictions.** On the 106 times both it and our old radar predictions had a
  forecast, the nowcast alone was right 29 times with 3 false alarms; ours, 35 right with 16
  false. Our predictions are not our alarm's decisions: the watch's state, the model and the
  station were not in them.
- **The three showers the nowcast missed** (13 Dec 20:00, 14 Dec 09:30, 17 Dec 12:15).
  - On 14 December the rain formed and grew in place. The site stayed dry for 75 min while rain
    sat 6-10 km off, moving 3-7 km/h, then 0.04 mm/h fell over the site at 09:30.
  - Extrapolation carries existing rain; it cannot forecast rain that forms.
  - IMPROVER, which blends the Met Office's own nowcast with the models, gave 84% for 09:00 that
    day, from a blend out by 07:50, and 84% for 13:00 on 17 December. Hence IMPROVER_DUE.
- **Second check: the minute rain gauges.** These are Altnahinch Filters and Giant's Causeway,
  15-18 km off, kept from 10 December. They had rain within 30 min of 14 of the 26 showers.
  Gauges that far off often miss a shower over the site; they show the composite is not
  inventing showers, no more.

**IMPROVER, corrected** (`--improver-replay 7`): the blend published an hour or more before
each hour, 136 hours. Available 22-82 min ahead (median 73), measured from each file's own
publication time:

| IMPROVER said | Hours | Rain seen |
|---|---|---|
| under 10% | 57 | 0% |
| 10-30% | 40 | 18% |
| 30-60% | 19 | 26% |
| over 60% | 20 | 60% |

**Switched.** `rain.py` now reads `metoffice.look()`: the composite, the nowcast, and IMPROVER's
newest file of each hour (read the Met Office's documented rolling-blend way), with the
station's report. `warning_state` decides:
- **here:** rain over the site;
- **due:** the blend at 60% or more within 45 min, or the nowcast due within 45 min;
- **unknown:** the site or the next 45 min unmeasured, no nowcast, or no fresh composite. With no
  fresh composite the blend alone can still make it due. It never reads dry.

**Removed:**
- From `rain.py`: RainViewer's tiles and their decoding (`_pixel`, `_frame`, `_keep_map`), our
  movement (phase correlation, the satellite's and the model's winds) and our arrival
  extrapolation, `model_rain()`, UNKNOWN_KM and MODEL_PAST_MIN.
- From `feeds.py`: `ukv_rain()`.
- From `metoffice.py`: its separate radar round, which the watch's own look replaces.
- `rain.py` is 395 lines, from 566.
- The stream's radar overlay is drawn from the composite.
