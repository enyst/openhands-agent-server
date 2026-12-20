# Experimental Verify evidence for 2026-12-20

Server and SDK main `3f12276160c7995aa61199c86d21e4adf47d3a14bc50a31b50963dd0c6c5c156` was verified with Canvas main `7ebf1c5cadcc4c7ea639e37dc704839b1d206f2f33cfb7384caf8cacac47a73a`. The [paired boot](paired-source.json) records Server and SDK 1.67.0, Canvas build `da84ef5efc8667ca`, and the Canvas minimum Server version of 1.64.0. All runs used isolated synthetic state and a zero paid-provider budget.

The previous `F18.agent-schema` assertion passed at the accepted baseline and failed twice on the pinned main. The default summarizing condenser lacked only the two fields belonging to the agent-controlled condenser added in [Server #24](https://github.com/enyst/openhands-agent-server/pull/24). The updated recipe checks every other shared and OpenHands key against the default settings. It checks the exact values of the two variant-specific fields after saving and restores the original condenser. The [two fresh server replays](server-agent-schema.json) also passed the adjacent conversation schema and sparse-update checks.

The new `S04.message-queue`, `S04.message-queue-controls`, and `S04.message-queue-persistence` recipes exercise the in-process SDK with a gated scripted model. They verify FIFO delivery for `run()` and `arun()`, retention after failure, immediate idle delivery, removal and send-now while the first call is active, and restoration of the queued entry after pausing and opening from disk. The send-now trace places the user message after the tool observation and before the agent reply. The [SDK replay](sdk-queue.json) also covers the adjacent turn-pickup recipe. The [static checks](static-checks.json) include route coverage and the comparison against the baseline. Its 14 added routes and one new deprecation are separate from the verifier changes in this PR.

```sh
control-agent-server map run --file F18 --only F18.get-defaults,F18.agent-schema,F18.conversation-schema,F18.conversation-diff --fresh --record --keep-going --repeat 2
sdk-map run --file S04 --only S04.message-queue,S04.message-queue-controls,S04.message-queue-persistence,S04.turn-pickup
```

Both accepted baselines stay at `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`. A full maintenance pass is required for the bootstrap range. Coverage still needs the remaining Server and SDK families and entry points, linked-issue replays, and cases that require a live provider, hosted service, or release fixture. The Responses reasoning callback and planning-tool recipe still fail on both the tested main and baseline. There is no dependency PR.
