# EQ3 Pro Dec backlash: data and code

**The report is on my site: https://ryanclinton.uk/astro/2026-12-07-dec-backlash-investigation/**

This folder holds only the data and the code behind that report. Independent test results are collected in [issue #2](https://github.com/Ryan-Clinton/telescopeyoke/issues/2).

- `stepped_reversals.csv`: every move of the stepped reversal tests, by load and before and after the mesh change. Columns: motor counts, and the tube's movement along and across Dec.
- `reversal_looks.csv` and `reversal_moves.csv`: the continuously watched reversals (continuous, quick-step and paused-step trials, and the run-up series).
- `holds.csv`: the motor-stopped holds inside the slack.
- `gear_video_vs_counts.csv`: the gear video set against the motor board's counts.
- `make_report.py`: `plot` redraws the report's figures from these files. `export` rebuilds the files from the telescope's own records.
- `fig*.png`: the figures as drawn.
