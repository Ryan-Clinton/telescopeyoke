# Synthetic reference data

Written 30 November 2026. Synthetic data here is for checking measures and for reproducers; it
is never evidence that a remover works on real data.

## Kinds

1. **Planted stars on a real starless background** (`controls.py`). The background is a real
   stack's Dark Star output, so its knots and filaments are real nebula and known not to be
   stars. 250 circular Gaussian stars (sigma 2.2 px, heights 0.05 to 0.7, log-uniform, seed 1)
   are added at known places. Truth: the background. Each measure is read on outputs of known
   size: the truth, 1%, 5% and 20% of the stars left, unchanged, black, a heavy blur, residues of
   both signs, and tile seams.
2. **Planted filaments** (`controls.py`, `lineplant.py`): stars.py's six lines (Gaussian across,
   sigma 2.5 px, 120 px along, seed 11) at 5 times the input's robust noise, in Dark Star's
   input domain. Truth: the plant as it went in, after clipping.
3. **Fully synthetic fields** (made 30 November: `synthfield.py` first version, `synth2.py` second, every part kept; a prototype, not the full suite): a background from a random-phase power-law field
   with a nebula's slope, stars with a measured PSF (Moffat), knots of star-like size but of
   nebula's profile, and noise from a measured stack. The only kind that can be published, so the
   minimal public reproducer comes from here.

## Rules

- Seeds, amplitudes and the code that made each field are recorded; each field is kept frozen
  with its hashes, like the Phase 0 inputs.
- Kind 1 uses Dark Star's own output as background, which favours what Dark Star keeps: it
  checks the measures, not Dark Star.
- Kinds 1 and 2 are built from contributors' data: development only, never published or sent.
- A reproducer built from development findings stays development data; it never counts as
  validation.
