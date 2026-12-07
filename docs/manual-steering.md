# Manual telescope steering

Status: TODO — agreed direction, 7 December 2026. Documentation only; do not interrupt the current Dec mechanical investigation to implement this.

## Objective

Let the owner steer the telescope directly from a PC, phone or tablet on the home LAN while viewing the live camera image. This is a simple wireless handset for manual target acquisition, not an autonomous search or imaging project.

## Interface

- Add WASD and arrow-key controls and touchscreen directional buttons to the existing browser interface, with a prominent Stop button and spacebar stop.
- Up/down/left/right mean where the telescope is to point in the displayed upright view, not where existing features should move in the frame.
- Press and hold to move; release to stop. Adjustable speed and small jogs for fine positioning.
- Keep camera and mount connections open and update the picture while steering. Reuse valid local direction calibration; do not demand a new image match on every keypress. If a usable calibration is unavailable, offer clearly labelled motor-axis jogs rather than guessing.
- Reuse the shared movement and capture implementation, not a separate motion engine. No mosaicking or image recognition prerequisite.

## Operating mode and LAN access

Manual steering is only available during an explicitly enabled manual steering session. Default is disabled. Observation mode and manual steering are mutually exclusive, enforced on the server, including during transitions. Do not allow an automated job and manual control to command the mount simultaneously. Stop and safely release control before returning to observation.

Use a simple password or random session access key for the home LAN; no new native app, internet exposure, port forwarding or elaborate identity system. Do not put keys in URLs, logs or source control. Enforce authentication on every movement request, not just on the displayed controls. Restrict the control service to the intended LAN and reject unauthorized origins/requests. Keep observation/status views read-only when manual mode is disabled.

The existing rule that port 8080 is read-only must be explicitly reconciled with this proposal before implementing control endpoints; the intended narrowly scoped exception is authenticated, explicitly enabled LAN manual steering. This document does not itself change running services or general mount permissions.

## Physical safety

- Retain existing mount limits, collision and solar avoidance, and other movement interlocks.
- The laptop owns the motion state and a short, bounded command lease/heartbeat: stop on key or touch release, loss of focus, missing heartbeat, disconnect, mode exit or fault. Do not rely solely on a browser delivering a stop event.
- One active steering client; reject concurrent motion commands and stale/replayed commands. Never resume a previous movement automatically after reconnect or restart.
- Provide a readily accessible stop control. Keep the existing emergency stop path available independently of the steering interface.

## Done when

Demonstrate on the simulator first: unauthorized requests and requests in observation mode cannot move the mount; hold/release and stop work; a dropped client or expired command stops motion; competing automation cannot move concurrently; limits are enforced.

Then demonstrate on the real mount, within existing safety rules: steer in all four directions from a Windows browser and a phone, with prompt live image feedback and no hardware reconnect per movement. Verify that returning to observation mode disables steering.

Keep it small. No research programme, separate C++/Android application or replacement web server is required.
