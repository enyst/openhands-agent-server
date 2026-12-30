# Nightly Server Verify evidence for December 24, 2026

- Canvas main `58a5e15bce8dd7a541c978b3da2dfadab7124a0a803657c25c76b355edd48445`
- Server and SDK main `9e0bb8f3b0c286ab2e949c446f91153a6ae955186507f5ce1a5ad1e548419eb0`
- Paired boot check used Canvas build `c43fc0b3bd0e3804` and Server `1.67.0`. Canvas requires at least `1.64.0`.

The F06 common setup had required a DeepSeek credential even for conversations that never call a model. The revised setup always uses loopback placeholder conversations for those checks. Each live recipe sets up its provider separately. The old in-flight recipe expected immediate persistence. At the pinned head, the SDK parks the message in its inbox until the active step exits. [Pinned SDK implementation](https://github.com/enyst/openhands-agent-server/blob/9e0bb8f3b0c286ab2e949c446f91153a6ae955186507f5ce1a5ad1e548419eb0/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py#L2699-L2706)

The revised in-flight check holds a real terminal tool call with a scripted loopback model. Two sends using the same chosen message ID return promptly. The log stays unchanged while the tool is in flight, then saves the message once and includes it in the next model request. The REST resend recipe also checks the first saved text after a Server restart. The previous timing recipe reproduced its historical expected failure on the December 8 baseline.

Run the map check, then replay on fresh state with `tmux` available.

```sh
control-agent-server map check
control-agent-server map run --file F06 --fresh --record --keep-going \
  --only F06.send-during-tool-call,F06.send-message-id,F06.send-image,F06.ws-delete-close,F06.send-sender-errors,F06.send-no-run
```

All seven selected feature IDs passed, including the sender prerequisite. The run deliberately set a synthetic proxy on an unused loopback port to detect any provider validation during shared setup. The evidence includes the measured POST times, stored IDs, and presence checks for both model requests. [F06 evidence](F06-evidence.json)

The DeepSeek live branches remain blocked. Full maintenance coverage and linked-issue replays are incomplete, so the Server and SDK baselines stay at `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`.
