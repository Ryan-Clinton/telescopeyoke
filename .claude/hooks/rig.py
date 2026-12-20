#!/usr/bin/env python3
"""The owner's rig as it is now, in front of the agent without being asked.

SessionStart and UserPromptSubmit. At the start of a session and after
each compaction (SessionStart fires for both), the "As it is now" block of
docs/agents/owner-rig.md is added; with a message about the hardware only
when this session has not had the block as it now stands. A message
that says the owner changed something on the rig also gets a line asking
for that block to be updated in the same turn, so it is kept where every
session reads it and not only in the conversation it was said in.

3 December 2026: asked about the power while the mount would not turn, the
reply asked whether it ran on a battery and through a splitter. The notes
had the supply; the owner's account of the wiring that morning was in
another session and never written down.

Only on a checkout with CLAUDE.local.md (the owner's own). Never blocks:
any failure adds nothing.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NOTES = ROOT / "docs" / "agents" / "owner-rig.md"

HARDWARE = re.compile(r"\b(mount|dec|ra axis|motor\w*|gears?|worm|bearing|power\w*|volt\w*|amps?|supply|psu|"
                      r"lead|leads|cables?|wir\w*|plug\w*|sv241|hub|usb|wi-?fi|camera|cooler|focuser|"
                      r"wheel|guide ?cam\w*|guide ?scope|dovetail|tripod|clutch|home)\b", re.I)
CHANGED = re.compile(r"\b(i(?:'?ve| have)?|we(?:'?ve)?)\s+(?:\w+\s+){0,3}?(fitted|removed|took|taken|put|"
                     r"plugged|unplugged|moved|swapped|replaced|changed|wired|rewired|added|attached|"
                     r"mounted|ran|run|tightened|loosened|eased|adjusted|bought)\b|"
                     r"(?:\b(?:is|are|all|back)|'s)\s+(?:\w+\s+)?(?:plugged in|unplugged|connected|disconnected|"
                     r"set up|fitted|wired|fixed|broken|dead)\b", re.I)


def block():
    """The "As it is now" section's lines, or []."""
    lines = NOTES.read_text(encoding="utf-8").splitlines()
    try:
        start = lines.index("## As it is now")
    except ValueError:
        return []
    out = []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if line.strip():
            out.append(line)
    return out


def main():
    try:
        if not (ROOT / "CLAUDE.local.md").exists():
            return 0
        payload = json.loads(sys.stdin.read() or "{}")
        event = payload.get("hook_event_name", "")
        prompt = payload.get("prompt", "")
        if event == "UserPromptSubmit" and not HARDWARE.search(prompt):
            return 0
        lines = block()
        if not lines:
            return 0
        # Once a session, and again after each compaction (SessionStart
        # fires then too) or when the block itself changes: not with every
        # message, which only repeats it (context audit, 3 December 2026).
        import hashlib
        digest = hashlib.sha1("\n".join(lines).encode()).hexdigest()
        seen = ROOT / "cache" / "rig-hook" / re.sub(r"\W", "_", payload.get("session_id") or "none")
        given = seen.read_text().strip() if seen.exists() else ""
        changed = event == "UserPromptSubmit" and CHANGED.search(prompt)
        if event == "UserPromptSubmit" and given == digest and not changed:
            return 0
        seen.parent.mkdir(parents=True, exist_ok=True)
        seen.write_text(digest)
        text = ["The owner's rig as it is now (docs/agents/owner-rig.md, 'As it is now'; "
                "use it, never ask what it says):"] + lines
        if changed:
            text.append("The owner's message may say something on the rig changed: if so, update "
                        "'As it is now' in docs/agents/owner-rig.md this turn (dated, their words), "
                        "commit and push it. Something said to be there or working is taken as so "
                        "from now on, and used.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event or "UserPromptSubmit",
                                                 "additionalContext": "\n".join(text)}}))
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
