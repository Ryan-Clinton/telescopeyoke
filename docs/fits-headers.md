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
5. **Weather and sky:** the focuser's thermistor (10 k NTC on the Nano, `./focuser.py temp`) is the
   telescope's own air temperature; shoot.py already writes it as FOCTEMP when the focus watch has a
   reading (not on the 6 December NGC 2174 frames: to check why). Beyond it, the figures exist. `feeds.weather` already fetches
   the hour's temperature, dew point, humidity and wind (Open-Meteo, cached half-hourly): AMBTEMP, DEWPOINT,
   HUMIDITY, WINDSPD from it, with a comment saying modelled, not measured. The cloud methods' verdict for
   the frame's time (satellite, METAR, radar). Sky brightness: TY_BACK is the background already measured
   on each frame; once solved and calibrated it converts to MPSAS. These explain a bad frame or a photometry
   night afterwards (dew, haze, moonlight, cloud), which is why they belong on the frame.

Stacks (combined-*/final.fits) carry GAIN, FILTER, FOCALLEN and the masters used, but no DATE-OBS, OBJECT
or site, and no WCS until picture.py's solve writes one.
