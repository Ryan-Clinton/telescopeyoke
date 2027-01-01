#!/bin/sh
# The pretend telescope a directory's reviewer signs in to: one of the demo's own nights, without its raw frames or anything a
# person typed. ./scripts/relay-server/sample.sh DEMO-FOLDER NEW-FOLDER. Only what is named here is copied.
set -eu
from=${1:?the demo\'s folder} to=${2:?a new folder}
[ ! -e "$to" ] || { echo "$to is there already" >&2; exit 1; }
mkdir -p "$to/cache/phd2-sim-home/PHD2" "$to/web" "$to/frames"
here=$(cd "$to" && pwd)
for one in schedule.json demo_direct_mount.json demo_handset.json demo_sky.json last_solve.json focus.json kit.json; do
    [ ! -f "$from/cache/$one" ] || cp "$from/cache/$one" "$to/cache/"
done
for one in "$from"/web/latest.jpg "$from"/web/stack.jpg "$from"/web/session.json "$from"/web/[MN]*.jpg "$from"/web/[MN]*.json; do
    [ ! -f "$one" ] || cp "$one" "$to/web/"
done
for target in M81 M51 M94 M44 M45; do
    [ ! -d "$from/frames/$target" ] || (cd "$from/frames" && find "$target" -type f \( -name '*.json' -o -name '*.jsonl' -o -name '*.csv' \) -size -4000k \
        -exec cp --parents {} "$here/frames/" \; )
done
# Two of M81's runs with the start of their raw frames, so that the tools that stack, measure and search have something to work on, and
# do it in a minute or two. M81_RUNS: their folders. Then what such work needs beside them; M81_REFERENCE: the picture its searches are held against.
few=45
for run in ${M81_RUNS:-}; do
    into="$here/frames/M81/$(basename "$run")"
    mkdir -p "$into"
    find -L "$run" -maxdepth 1 -type f \( -name '*.json' -o -name '*.jsonl' -o -name difference.fits \) ! -name 'photometry*' -exec cp -L {} "$into/" \;
    find -L "$run" -maxdepth 1 -name 'light-*.fits' | sort | head -n $few | while read -r frame; do cp -L "$frame" "$into/"; done
    python3 - "$into" $few <<'PY'
import json, pathlib, sys
run, few = pathlib.Path(sys.argv[1]), int(sys.argv[2])
kept = [json.loads(line) for line in (run / "frames.jsonl").read_text().splitlines() if line.strip()]
(run / "frames.jsonl").write_text("".join(json.dumps(f) + "\n" for f in kept if f.get("index", 0) <= few))
rows = json.loads((run / "frames.json").read_text())
(run / "frames.json").write_text(json.dumps([f for f in rows if f.get("index", 0) <= few]))
(run / "restack.json").unlink(missing_ok=True)
PY
done
for one in candidates/M81.json landmarks/lamp.jpg landmarks/lamp.json landmarks/lamp.npy; do
    [ ! -f "$from/$one" ] || (cd "$from" && cp --parents "$one" "$here/")
done
[ ! -d "$from/calibration" ] || (mkdir -p "$to/calibration" && find "$from/calibration" -maxdepth 1 -type f -exec cp {} "$to/calibration/" \;)
[ ! -f "${M81_REFERENCE:-}" ] || (mkdir -p "$to/reference/M81" && cp "$M81_REFERENCE" "$to/reference/M81/v1.fits")
for run in ${M81_RUNS:-}; do
    TY_DEMO=1 TY_DATA="$here" "$(dirname "$0")/../../ty" restack "M81/$(basename "$run")"
    rm -f "$here/frames/M81/$(basename "$run")"/registered*.dat "$here/frames/M81/$(basename "$run")/live.fits"
done
rm -rf "$to/cache/jobs"          # the stacking's own
# Real stars of the fields the demo has shown, from public catalogues: a reviewer's first move need not wait a minute for them.
# The files themselves, never a link to where this computer keeps them. A night's setup may focus in others: ./ty simulator fields first.
[ ! -d "$from/cache/pretend-sky" ] || cp -rL "$from/cache/pretend-sky" "$to/cache/"
# PHD2's own simulator, guiding in the demo.
find "$from/cache" -name 'PHD2_GuideLog_*.txt' -size +2k -exec cp {} "$to/cache/phd2-sim-home/PHD2/" \;
# What a run keeps of the computer it was made on. The files a run names are where the sample will be (THERE).
there=${THERE:-/var/lib/telescopeyoke-reviewer/data}
find "$to" -type f \( -name '*.json' -o -name '*.jsonl' -o -name '*.csv' -o -name '*.txt' \) -exec sed -i -e "s#$here#$there#g" -e "s#$(cd "$from" && pwd)#$there#g" -e "s#$HOME/telescopeyoke/demo#$there#g" -e "s#$HOME#~#g" -e "s#$(id -un)#user#g" -e "s#$(hostname)#computer#g" {} +
# The last run and the pictures shown are then the same one.
TY_DEMO=1 TY_DATA="$here" python3 "$(dirname "$0")/sample_last_run.py" "$here"
du -sh "$to"
