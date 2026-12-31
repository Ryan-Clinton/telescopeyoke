#!/bin/sh
# The pretend telescope a directory's reviewer signs in to: one of the demo's own nights, without its raw frames or anything a
# person typed. ./scripts/relay-server/sample.sh DEMO-FOLDER NEW-FOLDER. Only what is named here is copied.
set -eu
from=${1:?the demo\'s folder} to=${2:?a new folder}
[ ! -e "$to" ] || { echo "$to is there already" >&2; exit 1; }
mkdir -p "$to/cache/phd2-home/PHD2" "$to/web" "$to/frames"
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
# Real stars of the fields the demo has shown, from public catalogues: a reviewer's first move need not wait a minute for them.
[ ! -d "$from/cache/pretend-sky" ] || cp -r "$from/cache/pretend-sky" "$to/cache/"
# PHD2's own simulator, guiding in the demo.
find "$from/cache" -name 'PHD2_GuideLog_*.txt' -size +2k -exec cp {} "$to/cache/phd2-home/PHD2/" \;
# What a run keeps of the computer it was made on.
find "$to" -type f \( -name '*.json' -o -name '*.jsonl' -o -name '*.csv' -o -name '*.txt' \) -exec sed -i -e "s#$HOME#~#g" -e "s#$(id -un)#user#g" -e "s#$(hostname)#computer#g" {} +
du -sh "$to"
