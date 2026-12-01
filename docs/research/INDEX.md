# Research index

Kept by hand. [README.md](README.md) beside it is only the archive leads, and
`./investigate.py --summary` rewrites it. Nothing here is moved or rewritten:
other records cite these files by path. Corrections are added, dated.

A downloaded release leaves out the raw tables and logs (csv, json, log) under
`darkstar-2026-11/experiments/`. Everything is
[on GitHub](https://github.com/Ryan-Clinton/telescopeyoke/tree/main/docs/research);
choose the release's tag there for the files as they were.

| Investigation | Dates | The question | Where it stands | Start at |
|---|---|---|---|---|
| Archive leads | 3 November 2026 | What explains each dip found in Kepler's light curves? | None is a discovery | [README.md](README.md), then one `KIC-*.md` each |
| Focuser stiffness | 20 October 2026 | Why would the 28BYJ-48 not turn the focuser? | The motor was replaced in November by a NEMA 17 ([the focuser](../focuser.md)) | [focuser-stiffness](focuser-stiffness-2026-10-20.md) |
| Mount protocols | 20 October 2026 | How could other mounts be driven? | Notes; what is planned is in [Mounts](../mounts.md) | [mount-protocols](mount-protocols-2026-10-20.md) |
| AstroBackyard | 21 November 2026 | What of its advice is useful here? | Reading notes | [astrobackyard](astrobackyard-2026-11-21.md) |
| Picture-processing methods | 21 November 2026 | What do the free sources say? | Reading notes, not tried unless said | [image-processing-methods](image-processing-methods-2026-11-21.md) |
| Our own denoiser | 22 November 2026 | Could a small network trained here beat a blur? | Not accepted; retired 23 November | [validation](../validation.md#our-own-denoiser-22-november-2026-retired-23-november-2026); files in [denoiser-2026-11-22](denoiser-2026-11-22/) |
| Desktop throughput | 23 November 2026 | What limits training on the desktop? | Measured | [its README](desktop-throughput-2026-11-23/README.md) |
| Free image tools | 23 to 27 November 2026 | Which free tools serve the picture pipeline? | Some used; star-removal scores corrected 30 November | [its README](free-tools-2026-11-23/README.md), [confirmation results](free-tools-2026-11-23/confirmation-results.md) |
| Dark Star in crowded fields | 29 November 2026 on | Where and why does its star removal fail? | Phases 0 to 2 done, gate 3 review; nothing sent | [its README](darkstar-2026-11/README.md), [gate 2](darkstar-2026-11/GATE2.md), [gate 3](darkstar-2026-11/GATE3.md), [plan](../darkstar-crowded-fields-plan.md) |

Siril and INDI work (`docs/upstream/`) is [with the pages on helping other projects](../README.md#helping-other-projects).
Observing records are in [nights](../nights/), the rig's own proofs in
[Validation](../validation.md).
