# Experimental Verify evidence for 2026-12-18

The tested Server and SDK source was `bcbd73d6abfba35cfedb12d8f928d9ee19631f118246fabeecbeb60a3b929d15`.
The paired Canvas source was `9a04e5dc9b17eed2f907acc1bb0d3a16465dcb295cb171f375c52e743afe503f` on build `0155b27992d2c3de`. The source Server and SDK reported 1.67.0, above the Canvas 1.64.0 minimum. The paired Canvas browser and standalone REST and WebSocket doctor probes passed. The focused Server recipes used fresh run-owned workspaces and the SDK used its isolated Python environment and scripted fixtures.

| Recipe | Observed result |
| --- | --- |
| `F13.stop` and adjacent execute/stop-idempotent | Keeping the second command behind a disposable file gate removed a race with the old five-second sleep. In two fresh runs, the stopped child exited with `-15` and no stdout. The separate command stayed pending until release, then emitted `QA_F13_OTHER` with exit 0. [Bash evidence](F13-stop-assertions.json) |
| `S04.turn-pickup` | A synthetic host socket observed the exact grouped pickups and finishes across two runs, with matching conversation IDs, unique pickup IDs and timestamps within the measured window. [Turn pickup](S04-turn-pickup.json) |
| `S04.pause-during-tool` | Pause returned while the tool was active. Its observation preceded the single pause event, and resume finished without another pause event. [Pause](S04-pause-during-tool.json) |
| `S20.trajectory-export` | The installed CLI emitted identical ordered NDJSON on stdout and with `--output`, preserved the input journal and exited 2 for missing input. The journal contained two synthetic events. [CLI evidence](S20-trajectory.json), [file comparison](S20-trajectory-file.json) and [synthetic export](S20-export.ndjson). |

The amended SDK map CLI ran the three newly indexed bullets and produced its [recipe ledger](sdk-ledger.json). The SDK structural check and lint and format checks for the new fixture passed.

This delta closes the listed verifier gaps. The bootstrap still lacks required provider, hosted runtime and other family or entry-point evidence, plus some upstream issue closure checks. The Server and SDK maintenance baselines remain `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`. There is no dependency PR.
