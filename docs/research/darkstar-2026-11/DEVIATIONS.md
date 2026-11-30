# Deviations from the plan

| Date | Deviation | Why | Effect |
|---|---|---|---|
| 2026-11-29 | The baseline covers 88 stacks, not the 53 named in the plan | The kept scores also hold the 20 AstrophotoMarket and 15 owner's stacks run the same way; the 20 are native mono, the denominator the camera question needed | More evidence; the 53 are reported within it |
| 2026-11-29 | "Fail" is judged by the rule added on 25 November 2026 (more than 10 points more star light left than our own removal, all stars or worst tenth), on Dark Star alone | The plan's absolute levels are for candidates and are not yet set; this rule is the one the failures were first found by | The 7 named stacks become 15 on the larger set; D31 B and G fail on Dark Star alone |
| 2026-11-29 | Reproduction used the desktop's 1.24.8 install and the kept stacks, on six stacks, not every failing one | Each CPU run takes 7 to 11 minutes; six cover the whole-image and selective failures, colour and mono, and two passes | The other nine failures rest on the kept scores alone |
| 2026-11-29 | Professional or contributor data is named in public by set number and target only | The register's privacy rule | None on the results |
| 2026-11-30 | The suite's graphical application was not run; its command line was | Same engine, scriptable, no clicking through a GUI | Reproduction "outside TelescopeYoke" rests on the command line |
| 2026-11-30 | V2.1.1 was run on the GPU only | Its CPU run would take about an hour for six stacks and GPU and CPU agreed on 1.24.8 | No CPU check of V2.1.1 |
| 2026-11-30 | V2.1.1 was installed in its own venv but shares the suite's runtime folder (`~/.local/share/SASpro/runtime`) | That is where the suite keeps its torch and models | The 1.24.8 runs were finished before it was installed; the runtime's torch version is unchanged (2.14.1) |
| 2026-11-30 | DS-P0-V211-001 ran 2.1.1 on inputs regenerated, not on the 1.24.8 run's files, and the regenerated inputs overwrote those files (same name) | `repro.py` rebuilt the input each run | Only the hashes of the 1.24.8 run's inputs remain; their difference cannot be measured. Superseded by DS-P0-FROZEN-001 on frozen inputs |
| 2026-11-30 | `repro.py` did not check the return code or remove an old output, and kept 12 log lines | Written for one pass | No run is known to have been scored stale (every one matched the kept scores); `frozen.py` replaces it for all later runs |
| 2026-11-30 | The suite's log does not name the device or tile size | The command line does not print them | The device is known from `--gpu` and capability 6.1; tile size from the code (512) |
