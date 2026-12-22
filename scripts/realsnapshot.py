#!/usr/bin/env python3
"""What a test run must leave alone in the real install, as a list of files
and their times: `realsnapshot.py save FILE` before, `realsnapshot.py check
FILE` after, which names every file changed (22 December 2026: tests had
overwritten the nights' plans and the mount's clock offset). The same
folders as tests/conftest.py's own guard, run from outside the run.

    ./ty realsnapshot save cache/migration/before.json
    ./ty realsnapshot check cache/migration/before.json
"""
import json
import sys
from pathlib import Path

import config

GUARDED = ("config.toml", "rigs", "cache", "frames", "web", "calibration", "horizon", "spots", "MOTION_LOCKED")
# The services that run beside a test run write these (the satellite timer,
# the status page, the session's hooks).
SERVICES = ("cache/jobs/", "cache/sent.jsonl", "cache/agent-log.jsonl", "cache/satellite/", "cache/meteosource_", "cache/weather8w_", "cache/improver_", "cache/metobs_", "cache/sky_predictions", "cache/sky_seen", "cache/rig-hook/", "cache/qa/",
            "cache/weathercentres_", "cache/cloud_", "cache/rain", "cache/news.seen", "cache/activity",
            "cache/usb_seen.json", "web/status.json", "web/index.html", "web/pictures.html", "web/clouds.jpg",
            "cache/migration/")


def snapshot(root=config.ROOT):
    seen = {}
    for name in GUARDED:
        top = root / name
        if top.is_file():
            seen[name] = top.stat().st_mtime_ns
        elif top.is_dir():
            for path in top.rglob("*"):
                rel = str(path.relative_to(root))
                if path.is_file() and not rel.startswith(SERVICES):
                    seen[rel] = path.stat().st_mtime_ns
    return seen


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2 or argv[0] not in ("save", "check"):
        print(__doc__)
        return 2
    path = Path(argv[1])
    if argv[0] == "save":
        path.write_text(json.dumps(snapshot()), encoding="utf-8")
        print(f"{len(json.loads(path.read_text()))} files noted")
        return 0
    before, after = json.loads(path.read_text(encoding="utf-8")), snapshot()
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    print(f"{len(changed)} files changed" + (": " + ", ".join(changed[:40]) if changed else ""))
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
