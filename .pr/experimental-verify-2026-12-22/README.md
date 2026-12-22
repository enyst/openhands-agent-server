# Experimental Verify nightly, 2026-12-22

Server and SDK were verified from `7cabeab5dc30d21a2b69149fc0652c4b22c09424027df75304ec6935c763c055`, paired with Canvas `8a7e8e3e67462044563163c08dda585e0d5d671846c2fb5f7a44444cb285eaeb`. The Canvas doctor matched build `ee4b2a3a874273be` and Server 1.67.0 against the 1.64.0 minimum. The independent Server run records its exact source in [the launch metadata](server-pin.json). Test state and credentials were disposable. The Server edit sequence used the existing loopback model fixture. The SDK attribution recipe never called a provider.

- `F39.flag-gates` passed with a placeholder agent. The advertised `message_edits` switch controls the implicit edit tool.
- `F39.agent-sees`, `F39.miss` and `F39.reaction-quotes-edit` passed. The [saved REST response](edited-reaction.json) quotes the edited text, and the loopback requests still contain the original message and edit result. `F39.tool` was blocked because it needs a live model. [Server ledger](f39-ledger.jsonl)
- `S04.conversation-sender` and `S04.message-author` passed. The author survived persistence and reload, the user event had no conversation sender, and the name and ID were absent from the model message. Unattributed events omitted the author field. [SDK replay](sdk-attribution-replay.json), [transcript](sdk-attribution-transcript.txt), [ledger](sdk-ledger.jsonl)
- [Server map validation](server-map-check.json) and [SDK map validation](sdk-map-check.json) passed.

Both accepted baselines stay at `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`. The broader bootstrap pass and linked-issue replays are incomplete. Provider-backed and hosted paths remain blocked. Retired reaction-switch references in F37 and remaining F18 recipes still need a separately verified update. The open documents PR #69 covers F36 document/tool verification and its own reaction setup. This change has no dependency PR.

## Follow-up lifecycle replay

`F05.pause-tool-step` originally timed out waiting for a third `full_state` frame. The old baseline took about 5.6 seconds to return from `POST /pause` and published two paused snapshots. The [non-blocking pause port in #34](https://github.com/enyst/openhands-agent-server/pull/34) makes a pause pending while the tool runs. On pinned main the reply returned within three seconds. The socket delivered the single tool observation, the paused status event and a final paused snapshot. The revised recipe checks that ordering, the unchanged tool outcome, and the single action, pause and provider request. [Baseline capture](f05-pause-baseline.json), [main capture](f05-pause-target.json)

`F05.restart-hard-tool-call` reported the same recovery text already present at the accepted baseline. The updated assertion verifies the actual text along with the same tool call ID, `server_restart`, non-retryable internal classification, REST readback and replay. `F05.interrupt-tool-call` passed as an adjacent check. [Lifecycle ledger](f05-ledger.jsonl), [recovered tool record](f05-recovered-tool.json)
