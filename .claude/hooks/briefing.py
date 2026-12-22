#!/usr/bin/env python3
"""SessionStart and UserPromptSubmit: says when the published briefing for
tonight has been overtaken by a new aim, programme, request or follow-up
(nightplan.outdated), so any session that talks about observing writes it
again before it answers. The page itself is marked at the same time.

20 December 2026: asked to look at the new picture aims and requests, a
session gave its revised plan in the conversation only, and the page kept
the morning's.

Says nothing when the briefing stands, when there is none, or once its night
is over. Never blocks: whatever goes wrong here, it exits 0.
"""
import os
import sys
from pathlib import Path

PROJECT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
SHOWN = 6


def main():
    try:
        sys.path.insert(0, str(PROJECT / "scripts" if (PROJECT / "scripts" / "policy.py").is_file() else PROJECT))
        import nightplan
        import records
        report = nightplan.newest()
        why = nightplan.outdated(report, records.read(nightplan.folder(report["evening"]) / "briefing.json"))
        if not why or why == ["that night is over"]:
            return 0
        print("Tonight's published briefing (planning.html) is OUT OF DATE: " + "; ".join(why[:SHOWN])
              + (f"; and {len(why) - SHOWN} more" if len(why) > SHOWN else "")
              + ". If this conversation is about what to observe, gather the facts (./ty plan --json), weigh them, and publish "
                "the new briefing (docs/night-planner.md) before replying. A session on other work leaves it.")
        nightplan.write_page(report)
    except Exception:  # noqa: BLE001 - never blocks
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
