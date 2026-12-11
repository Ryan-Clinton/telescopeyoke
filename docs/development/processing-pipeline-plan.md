# The picture pipeline: audit and plan (2 December 2026)

> **Superseded on 11 December 2026.** Pictures are made with Siril's own documented workflow (`docs/picture-workflow.md`); the custom processing this page plans or measures was removed. Kept as history.

For outside review. The failure: on 2 December 2026 the colour pictures of
IC 405 and NGC 2174 were made on the laptop, which has neither GraXpert nor
Seti Astro Suite Pro (both are on the owner's desktop, where every render of
23-29 November was made). `colour.py` printed that each tool was missing and
made the pictures anyway; one was sent to the owner's phone.

## What was found (measured in the code, 2 December)

| Where | What happens without the tool | Status |
|---|---|---|
| `colour.py` noise reduction | Was: "GraXpert is not installed", picture made without it | Fixed d9a573f: refused (`TOOL_MISSING`) |
| `colour.py` star separation (Dark Star) | Was: stars left in the nebula, said once | Fixed d9a573f: refused |
| `colour.py --preview` | New: the only way to make a picture without them; named `-preview` | d9a573f |
| `notify.py` | Was: sent any picture | Fixed d9a573f: a `-preview` picture is held back |
| Where colour runs | Only on the computer it is started on. `restack.py --on HOST` exists (`remote.py`) for stacking; nothing like it for colour | Open: step 1 |
| The desktop's setup | Hand-made: `~/telescopeyoke-laptop/freetools/code/am-pictures.sh`, its own copy of the code, tool paths in environment variables, its own config | Open: step 1 |
| Picture records (`colour.schema.json`) | Name each tool step, version, model file and hash | Exists; machine name not recorded: step 3 |
| Pictures posted to the diary | By hand, from whatever file is chosen | Open: step 4 |

## Plan

1. **`colour.py --on HOST`, through `remote.py`**, as `restack.py --on`
   does: send the stacks and the code, run there with the tools' paths
   taken from a small file on HOST (`~/telescopeyoke-laptop/freetools/tools.env`,
   written once from the paths `am-pictures.sh` uses), bring the picture and
   its record back. `[processing] host = "desktop"` in config.toml makes it
   the default when the tools are missing here; a laptop with the tools
   runs it locally. The hand-made script is then retired.
2. **Preflight before any picture**: the tools, their model files (the
   Dark Star model's hash, as `freetools.model` already reads), the stacks'
   coverage and star matches. Already refused today: missing stacks,
   frames apart, too few stars, a missing tool.
3. **Provenance**: the record gains the computer it ran on and every step
   skipped and why. A picture without a record is not sent.
4. **A gate before Telegram and the diary**: only a picture whose record
   says it was made with the validated tools (or the owner's explicit
   choice to leave one out) is sent or posted; everything else is said
   and held.
5. **The earlier pictures audited**: each `web/colour-runs/*.json` read for
   which tools ran, and the diary's posted pictures matched to them.

Each step is checked by making the same picture both ways (tools present,
tools absent) and seeing the second refused, and on the desktop by
comparing with the 23-29 November renders made by hand there. Whether
star separation removes the red rims, and whether SHO beats HOO for
IC 405, is judged on those pictures, not assumed.

## The same pictures on the desktop, 2 December (evidence)

Made with GraXpert (OIII, strength 0.6) and Dark Star on every filter, the
same stacks: IC 405 HOO's stars are white where the laptop's had red rims,
so star separation did remove them. Still wrong in both: a smeared band
down the right edge (inside the 87-93% "covered" crop, so the coverage test
passes a region few frames reach), and SHO comes out green-heavy (Ha as
green swamps it); HOO reads better for IC 405 at 79 min of OIII. NGC 2174
SHO was refused: the new SII stack (six sessions) frames 450 px away from
Ha, 58% shared. Both are owed before a picture is posted.
