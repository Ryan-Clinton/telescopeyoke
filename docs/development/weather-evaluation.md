# Weather: established products, tried (18 December 2026)

What each established product or library was found to give TelescopeYoke's site, checked by
using it, not from its documentation alone. The baseline is the present code (`clouds.py`,
`rain.py`). Nothing here replaces anything yet: each replacement is scored against the kept
nights first (`cache/sky_predictions.jsonl`, `sky_horizons.jsonl`, `sky_seen.jsonl`).

| Product | Tried | What it gives here | Blocker |
|---|---|---|---|
| EUMETSAT MTG Cloud Mask (EO:EUM:DAT:0678) | Downloaded through EUMDAC 00:41 UT 18 December (00:20-00:30 scan, 7.8 MB zip, read by Satpy `fci_l2_nc`, `cloud_state`): site pixel cloud free; within 10 km 29 free, 1 opaque; within 50 km 459 free, 82 partial, 228 opaque. Scoring against the kept nights still to do | The 23:40-23:50 UT full disc was listed at 00:00: about 10-20 min after its scan. 97,536 products | None: signed in 18 December (`eumetsat_login.py`) |
| Optimal Cloud Analysis (0684) | Catalogue search | Search timed out once (20 s) | As above |
| Cloud Top Temperature and Height (0681) | Catalogue search | Listed to 23:50 UT at 00:00 | As above |
| Atmospheric Motion Vectors (0676) | Catalogue search | Listed to 23:40 UT at 00:00 (20-min product) | As above |
| EUMDAC 4.0.0 | Installed (`cache/weather-venv`) | The official client: search, download, tailor. Since 16 December 2026 the Data Store APIs are v2 with OAuth2: EUMDAC 4.0.0 signs in with the user portal's username and password (`eumdac auth --interactive`), not a consumer key and secret; the old api-key page fails for a new account ("Unable to get or create subscriptions for user", 18 December). v1 ends in January 2027 | None now: `eumetsat_login.py` uses EUMETSAT's browser sign-in (authorisation code with PKCE, its Data Store guide's option 1), so an account signed in with Google needs no password; EUMETSAT gave a code at once on 18 December. The code lasts under a minute and is pasted into the command |
| Satpy 0.60.0 | Installed | Has `fci_l2_nc`, the reader for MTG FCI level 2 NetCDF (the cloud products) | Data, as above |
| pySTEPS 2.1.0 | Installed; run on a Met Eireann file | Its ODIM importer wants a composite (`projdef`): it failed on a single-radar volume | Needs a gridded composite (below) |
| Met Eireann open radar | Downloaded `T_PAGZ41_C_EIDB_20261217235000.h5` from https://opendata2.met.ie/radar/latest/, no account | ODIM H5rad 2.3 polar volumes (PVOL), every 5 min, 10 elevations, 1 km x 250 km, DBZH; Dublin radar (53.43 N, 6.24 W). The site is 183 km away: inside the range, but the 0.5 degree beam is about 3.5 km up there, over low showers. The Shannon file at the same time was empty (196 bytes). Hourly composites (PASH) only. CC BY 4.0 | For pySTEPS: gridding the volumes into a composite (wradlib), work not done |
| Open-Meteo UKV (in use) | Its own docs page read | "Hourly", updated "Every hour", and "UKMO open-data has an additional delay of 4 hours". The 15-minute steps are not the model's own | None: `rain.py` now says so in its line |
| Met Office Weather DataHub (account in use) | Its Land Observations key tried on Site-Specific and Atmospheric Models | Both refused it (HTTP 403): the key is per product | Subscribing to another product (free tiers exist) is a change to the owner's account |
| INDI Weather Safety Proxy | Run on its own server, properties listed | Runs a script (`WEATHER_SAFETY_SCRIPT`) or URL and turns its answer into INDI's weather state, which Ekos acts on (OK, Warning, Alert) | None technical: whether Ekos is to act on rain is the owner's choice |
| INDI weather drivers installed | Listed | `indi_openweathermap_weather`, `indi_watcher_weather`, `indi_sqm_weather` and others | OpenWeatherMap needs a key |
| OpenWeather One Call minute rain, Google Weather Nowcast | Not tried | | Both need billing details on file, even inside their free allowances |
| NWC SAF EXIM | Not tried | | Registration, an RTTOV licence and local processing; only if the ready-made products fall short |

## What follows

- The EUMETSAT cloud mask is the first replacement to try: it arrives in about 10-20 minutes and
  is the operational answer to "is this pixel cloud", the question `clouds.py`'s thresholds guess
  at. It needs only a free EUMETSAT account.
- For rain, Met Eireann's open volumes are free and cover the site, but only through one radar
  183 km off; RainViewer's picture (in use) already merges the UK and Irish radars. A ready-made
  minute forecast needs billing; pySTEPS needs a composite built first.
- `rain.warning_state()` is the one rain decision; the Weather Safety Proxy can run it as its
  script, so Ekos sees the same state the watch acts on.
