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
| Google Weather minute precipitation | Demo key got 18 December 10:45 UT (in `.env`, `GOOGLE_WEATHER_DEMO_KEY`); `forecast/minutes:lookup` and `forecast/hours:lookup` answer for the site | Minutes: 15-minute segments for 6 h (type, probability, mm), not single minutes. 10:45 UT: none in every segment while the radar had showers 1 km E at 10:10 and a shower over the site was extrapolated: to be scored against the radar and station, not trusted yet. 100 requests a day each | None for a trial; 100 a day is one look every 15 min |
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
   camera looks, 6 nights from 18 November to 5 December): on the 27 looks both could be
   judged on, the Cloud Mask 16 right, our own call 16 right; over all 36 it could be
   judged on, 21. Its commonest miss: clear at the site pixel with the camera seeing cloud
   (9). A tie on few nights, each night's looks not independent: no basis yet either way.
   The replacement (step 2) waits until, over at least 10 nights, it is right at least as
   often as ours on the same looks; `--scores` keeps the count.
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
