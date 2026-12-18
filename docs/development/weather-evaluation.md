# Weather: established products, tried (18 December 2026)

What each established product or library was found to give TelescopeYoke's site, checked by
using it, not from its documentation alone. The baseline is the present code (`clouds.py`,
`rain.py`). Nothing here replaces anything yet: each replacement is scored against the kept
nights first (`cache/sky_predictions.jsonl`, `sky_horizons.jsonl`, `sky_seen.jsonl`).

| Product | Tried | What it gives here | Blocker |
|---|---|---|---|
| EUMETSAT MTG Cloud Mask (EO:EUM:DAT:0678) | Downloaded through EUMDAC 00:41 UT 18 December (00:20-00:30 scan, 7.8 MB zip, read by Satpy `fci_l2_nc`, `cloud_state`): site pixel cloud free; within 10 km 29 free, 1 opaque; within 50 km 459 free, 82 partial, 228 opaque. Scoring against the kept nights still to do | The 23:40-23:50 UT full disc was listed at 00:00: about 10-20 min after its scan. 97,536 products | None: signed in 18 December (`eumetsat_login.py`) |
| Optimal Cloud Analysis (0684) | Catalogue search | Search timed out once (20 s) | As above |
| Cloud Top Temperature and Height (0681) | Downloaded 00:58 UT 18 December with the same sign-in | 86 MB a full disc every 10 min: too large to fetch each look; the Data Tailor (same sign-in) can cut a region | None for access; size |
| Atmospheric Motion Vectors (0676) | Downloaded 00:58 UT 18 December with the same sign-in (IR 3.8 um set, 3.4 MB) | Measured cloud-drift winds by height, every 20 min. The 00:20-00:40 UT set had 13 vectors within 150 km of the site (of 40,927), each with speed (m/s), direction, pressure (407-750 hPa there), height and their errors: few, and spread over levels, so a movement for one layer near the site rests on a handful; the 10.5 um set and the quality fields are to be read before using them | None |
| EUMDAC 4.0.0 | Installed (`cache/weather-venv`) | The official client: search, download, tailor. Since 16 December 2026 the Data Store APIs are v2 with OAuth2: EUMDAC 4.0.0 signs in with the user portal's username and password (`eumdac auth --interactive`), not a consumer key and secret; the old api-key page fails for a new account ("Unable to get or create subscriptions for user", 18 December). v1 ends in January 2027 | None now: `eumetsat_login.py` uses EUMETSAT's browser sign-in (authorisation code with PKCE, its Data Store guide's option 1), so an account signed in with Google needs no password; EUMETSAT gave a code at once on 18 December. The code lasts under a minute and is pasted into the command |
| Satpy 0.60.0 | Installed | Has `fci_l2_nc`, the reader for MTG FCI level 2 NetCDF (the cloud products) | Data, as above |
| pySTEPS 2.1.0 | Installed; run on a Met Eireann file | Its ODIM importer wants a composite (`projdef`): it failed on a single-radar volume | Needs a gridded composite (below) |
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
  183 km off; RainViewer's picture (in use) already merges the UK and Irish radars. Google Weather's
  minute forecast can be tried free with a Maps Demo Key (below); pySTEPS needs a composite built first.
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
   Google's rain segments are kept the same way, each beside the radar's answer of the
   same moment (`cache/rain_forecasts.jsonl`; the first, 11:43: radar rain 15 km off due in
   35 min, Google none in 6 h), to be judged against the radar and the station at the
   segments' own times once there are wet spells in it.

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

   What the change needs: the approach (gaps, the band and its edge, movement) works on a
   regional clear/cloud mask, not a single pixel. The Cloud Mask is that mask: Satpy can
   resample its full disc to the approach's own view (`View`: the same box and pixel
   grid), so `cloud_state == 1` takes the place of the 10.5 um threshold and the
   microphysics in one array, and everything after it stands. That is the replacement:
   `_mask`-making in `approach()` and `update()`, `microphysics()`, the cold-top and
   thin-cirrus colour rules and CLEAR_MARGIN go; the gap, band and edge code reads the new
   mask unchanged. The scan's 7-20 min delay against the WMS picture's is the one cost.
2. When the Cloud Mask scores at least as well as our call over the kept nights, it becomes
   the site verdict, and these go: the 10.5 um mask against the darkest tenth in `update()`,
   `microphysics()` and its colour rules, and the high-cloud flags built on them.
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
