# FITS headers: what the light frames carry and what they lack

Checked 12 December 2026 against a real frame (frames/NGC2174/20261206-044554/light-0001.fits) and the
keywords Siril reads/writes (siril.readthedocs.io, file-formats/FITS) and NINA writes for a light frame.

Carried now: DATE-OBS, EXPTIME, GAIN, OFFSET, READSPD, XBINNING, CCD-TEMP, SET-TEMP, FILTER, FILTPOS,
FOCALLEN, INSTRUME, guiding (GUIDE*), and our own TY_* cards.

Missing, by worth:
1. **Wrong:** TELESCOP holds the camera ("183m"); it should be the telescope (150P). Calibration matching
   keys flats on TELESCOP, so changing it needs the old flats' value accepted too.
2. **For plate solving and photometry:** OBJECT (not on this frame), RA/DEC and OBJCTRA/OBJCTDEC (where
   the mount pointed: Siril's solver starts from them), SITELAT/SITELONG/SITEELEV, AIRMASS (Siril works it
   out from the site and position; AAVSO reports need it), IMAGETYP (LIGHT/DARK/FLAT/BIAS).
3. **For the sensor:** XPIXSZ/YPIXSZ (2.4 um; Siril's plate scale), YBINNING, EGAIN (e-/ADU, once
   SharpCap has measured it), ROWORDER (which way up the rows are).
4. **Kit:** FOCPOS (the focuser's position is counted), PIERSIDE,
   CENTALT/CENTAZ, APERTURE (150), FWHEEL, SWCREATE (TelescopeYoke and its version).
5. **Weather and sky:** the focuser's thermistor (10 k NTC on the Nano, `./ty focuser temp`) is the
   telescope's own air temperature; shoot.py already writes it as FOCTEMP when the focus watch has a
   reading (not on the 6 December NGC 2174 frames: to check why). Beyond it, the figures exist. `feeds.weather` already fetches
   the hour's temperature, dew point, humidity and wind (Open-Meteo, cached half-hourly): AMBTEMP, DEWPOINT,
   HUMIDITY, WINDSPD from it, with a comment saying modelled, not measured. The cloud methods' verdict for
   the frame's time (satellite, METAR, radar). Sky brightness: not TY_BACK (that is seconds from trigger to
   the frame arriving); frames.jsonl's measured background per frame, calibrated with a zero point, gives
   MPSAS in that filter. These explain a bad frame or a photometry
   night afterwards (dew, haze, moonlight, cloud), which is why they belong on the frame.

Stacks (combined-*/final.fits) carry GAIN, FILTER, FOCALLEN and the masters used, but no DATE-OBS, OBJECT
or site, and no WCS until picture.py's solve writes one.

## Done 12 December 2026

shoot.py writes, and stacking.KEPT now keeps: IMAGETYP, OBJECT, XPIXSZ/YPIXSZ, YBINNING, SITELAT/
SITELONG/SITEELEV, APERTURE, SWCREATE, TY_LNOIS (stacking.run_cards). Untried on the camera. picture.py's
working copies of the stacks keep the stacks' headers.

## Still to do, in order

1. Timing: DATE-OBS is the camera's trigger, not the exposure's start (altair.py); the lag is unmeasured.
   Write DATE-END and MJD-OBS, mark the start an estimate, and measure the lag (and the clock's NTP state)
   before transit timings are claimed to better than a second or so.
2. Calibration matching: darks match EXPTIME, GAIN, OFFSET, XBINNING, READSPD, SET-TEMP. INDI's frames have neither of the last two,
   so they match no dark and science refuses them. The Altair driver writes both from version 2.14, ours; frames of it from the real camera have both (two on 30 December), its test (C9) is still owed
   ([what it is](development/offering-to-indi.md#two-settings-missing-from-the-frames)). Add TY_LNOIS
   (absent = off, as every frame so far) and TY_BITS when either can change.
3. TELESCOP: carries the camera. Move to the telescope with an optical-train card, old flats mapped
   only where their light path is known.
4. Pointing: OBJCTRA/OBJCTDEC (the target asked for) apart from RA/DEC (the mount's or the solve's).
5. Stacks: DATE-BEG/DATE-END/DATE-AVG, STACKCNT, the frames used; WCS from the solve.
6. Per-frame quality from frames.jsonl (FWHM, stars, background), weather with its source and age,
   Sun/Moon altitude and Moon distance, AIRMASS.
7. SATURATE, EGAIN, RDNOISE once SharpCap has measured the camera; CHECKSUM on archived products.
