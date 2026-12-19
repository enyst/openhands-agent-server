# Experimental Verify evidence for 2026-12-19

Server and SDK source `0758853691cceeb5c4b2495b1de1b72ab332dbb95c3beb05e026a69ffb720062` paired with Canvas source `75874ea7d0d26653e9cbeb37872343f21a0f044069a6ec8d94cad30e33a456bb`. The [paired boot](paired-boot.json) reports Server and SDK 1.67.0, Canvas build `38598b01875b8faa`, and Canvas's 1.64.0 minimum.

Server [#48](https://github.com/enyst/openhands-agent-server/pull/48) retired the Conversation reactions switch. The pinned Server returned eight switches, which the previous F18 catalog recipe rejected because it expected nine. The updated recipe checks the exact ordered catalog, labels, descriptions, initial state and rejection of the retired key. It checks all eight switches before and after restart, then verifies that Projects follows edits to the run's disposable settings file, including an unreadable file and restoration.

`control-agent-server map run --file F18 --only F18.experimental-features,F18.experimental-switch,F18.experimental-file-changes --fresh --record --repeat 2` passed twice in distinct loopback runs using disposable homes, an unrun placeholder conversation and the pinned product source. The [recipe results and response bodies](server-catalog.json) cover only those bullets. The structural map check also passed.

The Server and SDK maintenance baseline stays at `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`. The full bootstrap still requires model and hosted fixtures, closure replays, and other family and entry-point evidence. The F18 release-upgrade comparison needs a released Server reference available from the fork. The remaining F37 reaction recipes require their own replay. There is no dependency PR.
