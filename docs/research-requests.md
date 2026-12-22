# Automated astronomical follow-up observations

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

A search through archive light curves can say that a star may dim again on a
certain night. Someone then has to look. `askedfor.py` lets another project
ask this telescope to.

The other project writes one small file for each star into a folder the two
share: where the star is, the filter and exposure, and when its events are
expected and how uncertain that is
(`schemas/askedfor.schema.json`). TelescopeYoke then:

1. checks the request, and works out which events can be seen from here, in
   the dark and above the skyline (`./ty askedfor`);
2. shows it beside its own candidates when a night is planned. **A request is
   a candidate, never a command**: it is observed only once the evening's
   talk agrees it, within the mount's own limits;
3. measures the run as it ends, with [Photutils](https://photutils.readthedocs.io)
   against fixed comparison stars, and judges it;
4. writes an answer into the shared folder, with the measurement's own
   quality and what it does not show.

Before an event means anything, the star's usual brightness has to be known.
A usual-brightness night counts only when its run was measured and judged
good, in the filter wanted, outside the events, not because frames were
taken.

**Where it stands.** The first project to ask is the author's own
[SignalSearch](https://ryanclinton.uk/astro/signalsearch/), which searches
archive light curves for unusual stars; its claims are its own and are not
made here. On 20 December 2026 three of its stars were observed and measured
for the first time, on nights outside their expected events. Each run was
judged good, and each answer was "inconclusive", as it should be with one
night and no usual level yet. **No expected event has been observed.**

To use it, set `[plan] requests` in `config.toml` to the shared folder.
